"""Draw the article's charts from the warehouse.

Usage: python -I analysis/charts.py docs/charts

Colours: blue for Safaricom and M-Pesa, orange for Airtel and Airtel Money (the one the story is about), grey
for everyone else, and a single blue ramp for magnitudes. Every chart has a plain title and a source line.
"""
import os
import sys
import warnings
from decimal import Decimal
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import psycopg  # noqa: E402
from dotenv import load_dotenv  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

INK, INK_2, RULE = "#191919", "#666666", "#e3e3e0"
BLUE, ORANGE, MUTED, LIGHT, GREY = "#2370cd", "#f47230", "#b6d5f8", "#84b9f3", "#c9c9c6"
RAMP = ["#f4f8fd", "#b6d5f8", "#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e"]
CA = "Source: Communications Authority of Kenya, quarterly sector statistics reports, 2009/10 to 2025/26."
CA_CHARTS = CA + " Shares from 2022 read off the reports' charts."
CPI = " Prices: IMF consumer price index for Kenya, all items, quarterly average."

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 10, "text.color": INK, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
    "axes.edgecolor": RULE, "figure.dpi": 100, "savefig.dpi": 200,
})


def query(sql):
    with psycopg.connect(host=os.environ["WAREHOUSE_HOST"], port=os.environ["WAREHOUSE_PORT"],
                         dbname=os.environ["WAREHOUSE_DB"], user=os.environ["WAREHOUSE_USER"],
                         password=os.environ["WAREHOUSE_PASSWORD"]) as conn:
        d = pd.read_sql(sql, conn)
    for c in d.columns:
        if c == "as_of" or c.endswith("_as_of"):
            d[c] = pd.to_datetime(d[c])
        elif d[c].map(lambda v: isinstance(v, Decimal)).any():
            d[c] = d[c].astype(float)  # numeric columns arrive as Decimal
    return d


def titles(fig, title, subtitle, source):
    h = fig.get_figheight()
    fig.text(0.02, 1 - 0.12 / h, title, fontsize=14, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.42 / h, subtitle, fontsize=10, color=INK_2, va="top")
    fig.text(0.02, 0.015, source, fontsize=8, color=INK_2, va="bottom")


def plain_axes(ax, grid_axis="y"):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.grid(axis=grid_axis, color=RULE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def years(ax, step=2):
    ax.xaxis.set_major_locator(mdates.YearLocator(step))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def millions(v, _=None):
    return f"{v / 1e6:,.0f}m"


def quarter(ts):
    return ts.strftime("%b %Y")


def year_ticks(ax, qs, step=1):
    """Label a quarterly grid with years, each tick at the left edge of the year's first quarter."""
    ticks = [i for i, q in enumerate(qs) if q.month == 3 and q.year % step == 0]
    ax.set_xticks(ticks, [qs[i].year for i in ticks])
    ax.tick_params(axis="x", length=4, color=INK_2)


def save(fig, out, name):
    fig.savefig(out / f"{name}.png")
    plt.close(fig)


# --------------------------------------------------------------------------------------------------
def money_share_eras(out):
    """M-Pesa and Airtel Money's share of mobile money subscriptions, with the definition the table used."""
    d = query("""select as_of, entity, share_pct from marts.mart_market_shares
                 where market = 'mobile_money' and entity in ('M-Pesa', 'Airtel Money') order by as_of""")
    p = d.pivot(index="as_of", columns="entity", values="share_pct")
    fig, ax = plt.subplots(figsize=(10, 5.4))
    fig.subplots_adjust(left=0.07, right=0.84, top=0.83, bottom=0.1)
    eras = [("2013-01-01", "2018-01-01", "Registered"), ("2018-01-01", "2019-10-15", "Active"),
            ("2019-10-15", "2022-04-01", "Active registered"), ("2022-07-01", "2026-09-01", "Share charts")]
    for i, (a, b, label) in enumerate(eras):
        if i % 2 == 0:
            ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color="#f6f6f4", linewidth=0)
        ax.text(pd.Timestamp(a) + pd.Timedelta(days=40), 103, label, fontsize=8.5, color=INK_2, va="bottom")
    for name, color in [("M-Pesa", BLUE), ("Airtel Money", ORANGE)]:
        s = p[name]
        # break the line across the gap between the last table (2021) and the first chart (2022)
        for part in (s[s.index < "2022-07-01"], s[s.index >= "2022-07-01"]):
            ax.plot(part.index, part.values, color=color, linewidth=2.2, marker="o", markersize=3.2)
        last = s.dropna()
        ax.text(last.index[-1] + pd.Timedelta(days=60), last.iloc[-1], f"{name} {last.iloc[-1]:.1f}%",
                va="center", fontsize=10, color=INK, fontweight="bold")
    ax.annotate("Airtel Money's count falls from 3.5m\nto 0.33m when only active\nregistered accounts count",
                xy=(pd.Timestamp("2019-12-31"), 1.1), xytext=(pd.Timestamp("2017-03-01"), 32),
                fontsize=8.5, color=INK, arrowprops=dict(arrowstyle="-", color=INK_2, linewidth=0.8))
    ax.set_ylim(0, 110)
    ax.set_yticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
    ax.set_xlim(pd.Timestamp("2013-01-01"), pd.Timestamp("2026-09-01"))
    years(ax)
    plain_axes(ax)
    titles(fig, "M-Pesa still has almost nine in ten mobile money users, down from 97% at the end of 2023",
           "Share of mobile money subscriptions. Shaded bands show what the Authority counted as a subscription.",
           CA_CHARTS)
    save(fig, out, "money_share_eras")


def airtel_index(out):
    """Implied subscriptions in the chart era, indexed to December 2023, when Airtel Money's run began."""
    d = query("""select as_of, entity, subscriptions from marts.mart_implied_subscriptions
                 where market = 'mobile_money' and entity in ('M-Pesa', 'Airtel Money') and as_of >= '2022-09-30'
                 order by as_of""")
    p = d.pivot(index="as_of", columns="entity", values="subscriptions")
    base = p.loc["2023-12-31"]
    idx = p / base * 100
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.9), gridspec_kw={"width_ratios": [1.35, 1]})
    fig.subplots_adjust(left=0.07, right=0.97, top=0.8, bottom=0.14, wspace=0.3)
    for name, color in [("M-Pesa", BLUE), ("Airtel Money", ORANGE)]:
        a1.plot(idx.index, idx[name], color=color, linewidth=2.2, marker="o", markersize=3.2)
        a1.text(idx.index[-1] + pd.Timedelta(days=30), idx[name].iloc[-1], f"{name}\n{idx[name].iloc[-1]:.0f}",
                va="center", fontsize=9, color=INK)
    a1.axhline(100, color=INK_2, linewidth=0.8)
    a1.set_xlim(pd.Timestamp("2022-08-01"), pd.Timestamp("2026-12-15"))
    a1.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2023, 2027)])
    a1.xaxis.set_major_locator(mdates.YearLocator())
    a1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    a1.set_title("Subscriptions, December 2023 = 100", loc="left", fontsize=10, color=INK)
    plain_axes(a1)
    # quarterly change in share, in percentage points
    s = query("""select as_of, share_pct from marts.mart_market_shares
                 where market = 'mobile_money' and entity = 'Airtel Money' and as_of >= '2023-09-30' order by as_of""")
    s["change"] = s["share_pct"].diff()
    s = s.dropna()
    colors = [ORANGE if v > 0 else GREY for v in s["change"]]
    a2.bar(range(len(s)), s["change"], color=colors, width=0.66, edgecolor="white", linewidth=1.5)
    a2.set_xticks(range(len(s)), [t.strftime("%b\n%y") if t.month in (3, 9) else "" for t in s["as_of"]],
                  fontsize=8.5)
    a2.axhline(0, color=INK_2, linewidth=0.8)
    a2.set_title("Change in Airtel Money's share, points", loc="left", fontsize=10, color=INK)
    plain_axes(a2)
    titles(fig, "Airtel Money grew fivefold in two and a half years, and the gains are slowing",
           "Subscriptions are each provider's share on the Authority's chart times the market total.",
           CA_CHARTS)
    save(fig, out, "airtel_index")


def net_additions(out):
    """Waterfall from the December 2023 market to June 2026: who took the new mobile money subscriptions."""
    d = query("""select as_of, entity, subscriptions, market_total from marts.mart_implied_subscriptions
                 where market = 'mobile_money' and as_of in ('2023-12-31', '2026-06-30')""")
    start = d[d["as_of"] == "2023-12-31"]["market_total"].iloc[0]
    end = d[d["as_of"] == "2026-06-30"]["market_total"].iloc[0]
    p = d.pivot(index="entity", columns="as_of", values="subscriptions")
    p.columns = ["a", "b"]
    gain = (p["b"] - p["a"]).sort_values(ascending=False)
    steps = [("M-Pesa", gain["M-Pesa"], BLUE), ("Airtel Money", gain["Airtel Money"], ORANGE)]
    rest = end - start - gain["M-Pesa"] - gain["Airtel Money"]
    steps.append(("T-Kash and rounding", rest, GREY))
    fig, ax = plt.subplots(figsize=(9, 5))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.83, bottom=0.1)
    ax.bar(0, start, color=GREY, width=0.6, edgecolor="white")
    ax.text(0, start + 0.6e6, f"{start / 1e6:.1f}m", ha="center", fontsize=10)
    level = start
    for i, (name, v, color) in enumerate(steps, start=1):
        ax.bar(i, v, bottom=level, color=color, width=0.6, edgecolor="white")
        share = v / (end - start) * 100
        label = f"+{v / 1e6:.1f}m\n{share:.0f}% of the growth" if abs(v) > 0.3e6 else f"{v / 1e6:+.2f}m"
        ax.text(i, level + max(v, 0) + 0.6e6, label, ha="center", fontsize=9.5)
        ax.plot([i - 0.7, i - 0.3], [level, level], color=INK_2, linewidth=0.8)
        level += v
    ax.bar(len(steps) + 1, end, color=GREY, width=0.6, edgecolor="white")
    ax.text(len(steps) + 1, end + 0.6e6, f"{end / 1e6:.1f}m", ha="center", fontsize=10)
    ax.set_xticks(range(len(steps) + 2), ["Dec 2023"] + [s[0] for s in steps] + ["Jun 2026"])
    ax.yaxis.set_major_formatter(millions)
    ax.set_ylim(0, 62e6)
    plain_axes(ax)
    titles(fig, "M-Pesa still took most of the new mobile money users",
           "Mobile money subscriptions, December 2023 to June 2026, and which provider added them.",
           CA_CHARTS)
    save(fig, out, "net_additions")


def share_dumbbell(out):
    """Each operator's share in three markets, December 2023 against June 2026."""
    d = query("""select market, entity, as_of, share_pct from marts.mart_market_shares
                 where as_of in ('2023-12-31', '2026-06-30')""")
    p = d.pivot_table(index=["market", "entity"], columns="as_of", values="share_pct").reset_index()
    p.columns = ["market", "entity", "a", "b"]
    markets = [("sim", "SIM subscriptions"), ("mobile_money", "Mobile money"), ("broadband", "Mobile broadband")]
    rename = {"Finserve (Equitel)": "Finserve", "Jamii Telecom": "Jamii"}
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 4.4), sharex=True)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.76, bottom=0.14, wspace=0.55)
    for ax, (m, label) in zip(axes, markets):
        g = p[p["market"] == m].sort_values("b")
        y = np.arange(len(g))
        for yi, (_, r) in zip(y, g.iterrows()):
            ax.plot([r["a"], r["b"]], [yi, yi], color=GREY, linewidth=2, zorder=1)
        color = [ORANGE if e.startswith("Airtel") else BLUE if e in ("Safaricom", "M-Pesa") else INK_2
                 for e in g["entity"]]
        ax.scatter(g["a"], y, s=34, facecolor="white", edgecolor=color, linewidth=1.6, zorder=2)
        ax.scatter(g["b"], y, s=40, color=color, zorder=3)
        ax.set_yticks(y, [rename.get(e, e) for e in g["entity"]])
        for yi, (_, r) in zip(y, g.iterrows()):
            ax.text(max(r["a"], r["b"]) + 3, yi, f"{r['b']:.1f}", va="center", fontsize=8.5, color=INK)
        ax.set_xlim(0, 112)
        ax.set_xticks([0, 50, 100], ["0%", "50%", "100%"])
        ax.set_title(label, loc="left", fontsize=10, color=INK)
        plain_axes(ax, grid_axis="x")
    fig.legend(handles=[plt.Line2D([], [], marker="o", color="none", markerfacecolor="white", markeredgecolor=INK_2,
                                   label="December 2023"),
                        plt.Line2D([], [], marker="o", color="none", markerfacecolor=INK_2, markeredgecolor=INK_2,
                                   label="June 2026")],
               loc="upper right", bbox_to_anchor=(0.98, 0.93), ncol=2, frameon=False, fontsize=9)
    titles(fig, "Airtel gained in mobile money while Safaricom gained in SIMs",
           "Market share, December 2023 (open) and June 2026 (filled). Labels give June 2026.", CA_CHARTS)
    save(fig, out, "share_dumbbell")


def sim_history(out):
    d = query("""select as_of, entity, share_pct from marts.mart_market_shares where market = 'sim'""")
    groups = {"Safaricom": "Safaricom", "Airtel": "Airtel", "Telkom": "Telkom", "Essar (yu)": "Essar (yu)",
              "Finserve (Equitel)": "Finserve and Jamii", "Jamii Telecom": "Finserve and Jamii"}
    d["group"] = d["entity"].map(groups).fillna("Finserve and Jamii")
    p = d.pivot_table(index="as_of", columns="group", values="share_pct", aggfunc="sum").fillna(0)
    order = ["Safaricom", "Airtel", "Telkom", "Essar (yu)", "Finserve and Jamii"]
    colors = [BLUE, ORANGE, LIGHT, GREY, "#8f8f8c"]
    p = p[order]
    # an empty row in the gap between the tables (to December 2021) and the charts (from September 2022)
    p.loc[pd.Timestamp("2022-03-31")] = np.nan
    p.loc[pd.Timestamp("2022-06-30")] = np.nan
    p = p.sort_index()
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.07, right=0.82, top=0.83, bottom=0.1)
    ax.stackplot(p.index, *[p[c].values for c in order], colors=colors, edgecolor="white", linewidth=0.6)
    tops = p.ffill().iloc[-1].cumsum()
    for c, top, v in zip(order, tops, p.ffill().iloc[-1]):
        if v > 1.5 and c != "Finserve and Jamii":
            ax.text(p.index[-1] + pd.Timedelta(days=50), top - v / 2, f"{c} {v:.1f}%", va="center", fontsize=9)
    small = p.ffill().iloc[-1]["Finserve and Jamii"]
    ax.text(p.index[-1] + pd.Timedelta(days=50), 99, f"Finserve and Jamii {small:.1f}%", va="center", fontsize=9)
    ax.axvspan(pd.Timestamp("2021-12-31"), pd.Timestamp("2022-09-30"), color="white", zorder=3)
    ax.text(pd.Timestamp("2022-05-10"), 50, "no\ndata", ha="center", va="center", fontsize=8, color=INK_2, zorder=4)
    ax.set_ylim(0, 100)
    ax.set_xlim(p.index[0], p.index[-1])
    ax.set_yticks(range(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)])
    years(ax)
    plain_axes(ax)
    titles(fig, "Safaricom has never held less than three in five SIMs",
           "Share of mobile subscriptions by operator. Airtel includes Zain before 2010, Telkom includes Orange.",
           CA_CHARTS)
    save(fig, out, "sim_history")


def concentration(out):
    d = query("select as_of, market, hhi from marts.mart_market_concentration order by as_of")
    fig, ax = plt.subplots(figsize=(10, 4.8))
    fig.subplots_adjust(left=0.08, right=0.83, top=0.82, bottom=0.1)
    ax.axhspan(2500, 10000, color="#f6f6f4", linewidth=0)
    ax.text(pd.Timestamp("2010-06-01"), 2600, "Above 2,500: highly concentrated (US merger guidelines)",
            fontsize=8.5, color=INK_2, va="bottom")
    for m, label, color in [("mobile_money", "Mobile money", ORANGE), ("sim", "SIMs", BLUE),
                            ("broadband", "Mobile broadband", LIGHT)]:
        g = d[d["market"] == m].set_index("as_of")["hhi"]
        for part in (g[g.index < "2022-07-01"], g[g.index >= "2022-07-01"]):
            if len(part):
                ax.plot(part.index, part.values, color=color, linewidth=2.2)
        nudge = {"sim": 350, "broadband": -350}.get(m, 0)
        ax.text(g.index[-1] + pd.Timedelta(days=60), g.iloc[-1] + nudge, f"{label} {g.iloc[-1]:,.0f}",
                va="center", fontsize=9)
    ax.set_ylim(0, 10000)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    ax.set_xlim(pd.Timestamp("2010-01-01"), pd.Timestamp("2026-09-01"))
    years(ax)
    plain_axes(ax)
    titles(fig, "All three markets are far past the usual line for high concentration",
           "Herfindahl-Hirschman index of subscription shares. 10,000 is a monopoly.", CA_CHARTS)
    save(fig, out, "concentration")


def p2p_real(out):
    d = query("""select as_of, provider, p2p_per_subscription n, p2p_per_subscription_real r
                 from marts.mart_value_per_user where provider in ('All providers', 'M-Pesa') order by as_of""")
    qs = pd.date_range("2015-12-31", "2022-06-30", freq="QE")
    r = d.pivot(index="as_of", columns="provider", values="r").reindex(qs)
    n = d.pivot(index="as_of", columns="provider", values="n").reindex(qs)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.08, right=0.83, top=0.82, bottom=0.1)
    ax.axvspan(pd.Timestamp("2020-03-16"), pd.Timestamp("2020-12-31"), color="#f6f6f4", linewidth=0)
    ax.text(pd.Timestamp("2020-03-25"), 3000, "Transfers under\nKSh 1,000 free", fontsize=8.5, color=INK_2)
    ax.plot(n.index, n["All providers"], color=GREY, linewidth=1.8, marker="o", markersize=2.8)
    ax.plot(r.index, r["All providers"], color=LIGHT, linewidth=2.2, marker="o", markersize=3)
    ax.plot(r.index, r["M-Pesa"], color=BLUE, linewidth=2.6, marker="o", markersize=3.6)
    m = r["M-Pesa"].dropna()
    ax.text(pd.Timestamp("2015-11-01"), 33500, f"M-Pesa, real, from KSh {m.iloc[0]:,.0f}", fontsize=9,
            color=INK, fontweight="bold")
    ax.text(m.index[-1] + pd.Timedelta(days=40), m.iloc[-1] + 600, f"KSh {m.iloc[-1]:,.0f}", fontsize=9,
            fontweight="bold")
    a = r["All providers"]
    ax.text(a.index[-1] + pd.Timedelta(days=40), a.iloc[-1] - 300, f"All providers, real\nKSh {a.iloc[-1]:,.0f}",
            fontsize=9, va="top")
    ax.text(pd.Timestamp("2016-02-01"), n["All providers"].iloc[0] - 2400, "All providers, shillings of the day",
            fontsize=9, color=INK_2)
    ax.set_ylim(0, 40000)
    ax.set_xlim(pd.Timestamp("2015-10-01"), pd.Timestamp("2022-08-15"))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    years(ax, 1)
    plain_axes(ax)
    titles(fig, "Money sent per M-Pesa user was flat in real terms until 2020, then stepped up",
           "Person-to-person transfers per mobile money subscription per quarter. Real values in June 2022 shillings.",
           CA + CPI)
    save(fig, out, "p2p_real")


def p2p_index(out):
    d = query("""select as_of, p2p_value_real v, subscriptions s, cpi_index c, p2p_per_subscription_real r
                 from marts.mart_value_per_user where provider = 'All providers' order by as_of""").set_index("as_of")
    idx = d / d.iloc[0] * 100
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.subplots_adjust(left=0.07, right=0.76, top=0.82, bottom=0.1)
    series = [("v", "Value sent, real", BLUE, 2.4), ("s", "Subscriptions", LIGHT, 2),
              ("r", "Value per subscription, real", ORANGE, 2.4), ("c", "Consumer prices", GREY, 2)]
    for col, label, color, lw in series:
        ax.plot(idx.index, idx[col], color=color, linewidth=lw)
        nudge = {"c": 6, "r": 0, "s": -6}.get(col, 0)
        ax.text(idx.index[-1] + pd.Timedelta(days=50), idx[col].iloc[-1] + nudge, f"{label} {idx[col].iloc[-1]:.0f}",
                va="center", fontsize=9)
    ax.axhline(100, color=INK_2, linewidth=0.8)
    ax.set_xlim(idx.index[0], pd.Timestamp("2022-07-31"))
    years(ax, 1)
    plain_axes(ax)
    titles(fig, "Real transfers doubled, half from more users and half from more per user",
           "Index, December 2015 = 100. Real value is in June 2022 shillings.", CA + CPI)
    save(fig, out, "p2p_index")


def devices(out):
    d = query("""select as_of, smartphones, feature_phones from marts.mart_market_totals
                 where smartphones is not null order by as_of""").set_index("as_of")
    fig, ax = plt.subplots(figsize=(9, 4.8))
    fig.subplots_adjust(left=0.08, right=0.84, top=0.82, bottom=0.1)
    ax.plot(d.index, d["smartphones"], color=BLUE, linewidth=2.4, marker="o", markersize=3.5)
    ax.plot(d.index, d["feature_phones"], color=GREY, linewidth=2.4, marker="o", markersize=3.5)
    for col, label in [("smartphones", "Smartphones"), ("feature_phones", "Feature phones")]:
        ax.text(d.index[-1] + pd.Timedelta(days=40), d[col].iloc[-1], f"{label}\n{d[col].iloc[-1] / 1e6:.1f}m",
                va="center", fontsize=9)
    cross = d[d["smartphones"] > d["feature_phones"]].index[0]
    ax.annotate(f"Smartphones pass feature\nphones in {quarter(cross)}", xy=(cross, d.loc[cross, "smartphones"]),
                xytext=(cross + pd.Timedelta(days=120), 22e6), fontsize=8.5,
                arrowprops=dict(arrowstyle="-", color=INK_2, linewidth=0.8))
    ax.set_ylim(0, 60e6)
    ax.yaxis.set_major_formatter(millions)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plain_axes(ax)
    titles(fig, "Smartphones overtook feature phones in 2023",
           "Devices on mobile networks, as reported in the summary of each quarterly report.", CA)
    save(fig, out, "devices")


def agents(out):
    d = query("""select as_of, mobile_money_agents a, mobile_money_subscriptions s from marts.mart_market_totals
                 where mobile_money_agents is not null and mobile_money_subscriptions is not null order by as_of""")
    d = d.set_index("as_of")
    d["per"] = d["s"] / d["a"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.6))
    fig.subplots_adjust(left=0.07, right=0.96, top=0.8, bottom=0.1, wspace=0.25)
    a1.bar(d.index, d["a"], width=70, color=BLUE)
    a1.yaxis.set_major_formatter(lambda v, _: f"{v / 1000:,.0f}k")
    a1.set_title("Mobile money agents", loc="left", fontsize=10, color=INK)
    a1.text(d.index[-1] + pd.Timedelta(days=60), d["a"].iloc[-1], f"{d['a'].iloc[-1] / 1000:,.0f}k", va="center", fontsize=8.5)
    a2.plot(d.index, d["per"], color=ORANGE, linewidth=2.2)
    a2.set_ylim(0, d["per"].max() * 1.15)
    a2.set_title("Subscriptions per agent", loc="left", fontsize=10, color=INK)
    a2.text(d.index[-1], d["per"].iloc[-1] + 12, f"{d['per'].iloc[-1]:.0f}", ha="center", fontsize=8.5)
    for ax in (a1, a2):
        years(ax, 3)
        plain_axes(ax)
    titles(fig, "The agent network grew faster than the users it serves",
           "Mobile money agents and subscriptions per agent, quarterly.", CA)
    save(fig, out, "agents")


def repeated_values(out):
    d = query("""select entity, as_of, count(*) n from marts.mart_repeated_values
                 where family = 'mobile_money' group by 1, 2""")
    pres = query("""select provider entity, as_of from marts.mart_mobile_money_providers
                    where subscriptions is not null and as_of < '2022-07-01'""")
    providers = ["M-Pesa", "Airtel Money", "Equitel Money", "T-Kash", "MobiKash", "Tangaza (Mobile Pay)", "yuCash"]
    qs = pd.date_range("2013-06-30", "2022-03-31", freq="QE")
    grid = np.full((len(providers), len(qs)), np.nan)
    for _, r in pres.iterrows():
        if r["entity"] in providers and r["as_of"] in qs:
            grid[providers.index(r["entity"]), qs.get_loc(r["as_of"])] = 0
    for _, r in d.iterrows():
        if r["entity"] in providers and r["as_of"] in qs:
            grid[providers.index(r["entity"]), qs.get_loc(r["as_of"])] = 1
    fig, ax = plt.subplots(figsize=(10.5, 3.9))
    fig.subplots_adjust(left=0.17, right=0.98, top=0.72, bottom=0.17)
    cmap = ListedColormap([MUTED, ORANGE])
    ax.pcolormesh(np.ma.masked_invalid(grid), cmap=cmap, vmin=0, vmax=1, edgecolors="white", linewidth=1.5)
    ax.invert_yaxis()
    ax.tick_params(which="both", length=0)
    ax.set_yticks(np.arange(len(providers)) + 0.5, providers)
    year_ticks(ax, qs)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(handles=[Patch(color=MUTED, label="Reported"),
                       Patch(color=ORANGE, label="At least one figure identical to the quarter before")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=9)
    titles(fig, "Small providers' figures were often last quarter's, carried forward",
           "", CA)
    save(fig, out, "repeated_values")


def restatements(out):
    d = query("""select family, entity, measure, as_of, change_pct from marts.mart_restatements
                 where was_restated order by abs(change_pct)""")
    names = {"total": "subscriptions", "prepaid": "prepaid", "postpaid": "postpaid", "agents": "agents",
             "subscriptions": "subscriptions", "deposits_value": "deposits",
             "mobile_broadband_subscriptions": "broadband subscriptions", "mobile_data_subscriptions":
             "data subscriptions", "mobile_money_agents": "mobile money agents", "sim_subscriptions":
             "SIM subscriptions", "mobile_money_subscriptions": "mobile money subscriptions", "smartphones":
             "smartphones", "m2m_subscriptions": "machine-to-machine SIMs", "feature_phones": "feature phones"}
    d["label"] = [f"{'Market' if e == 'Total' else e} {('mobile money ' if f == 'mobile_money' and m in ('agents', 'subscriptions') else '')}{names.get(m, m)}, {quarter(a)}"
                  for f, e, m, a in zip(d["family"], d["entity"], d["measure"], d["as_of"])]
    fig, ax = plt.subplots(figsize=(10, 8.2))
    fig.subplots_adjust(left=0.47, right=0.96, top=0.88, bottom=0.08)
    y = np.arange(len(d))
    colors = [ORANGE if abs(v) >= 50 else BLUE for v in d["change_pct"]]
    ax.hlines(y, 0, d["change_pct"], color=GREY, linewidth=1)
    ax.scatter(d["change_pct"], y, color=colors, s=36, zorder=3)
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xticks([-100, -10, -1, 0, 1, 10, 100, 1000, 10000],
                  ["-100%", "-10%", "-1%", "0", "1%", "10%", "100%", "1,000%", "10,000%"])
    ax.set_yticks(y, d["label"], fontsize=8.5)
    ax.axvline(0, color=INK_2, linewidth=0.8)
    notes = {"Telkom prepaid, Mar 2020": "prepaid and postpaid columns swapped",
             "Market deposits, Mar 2011": "later printed as a quarter's deposits",
             "Telkom postpaid, Mar 2020": "the same swap"}
    ax.set_yticks(y, [f"{lab} ({notes[lab]})" if lab in notes else lab for lab in d["label"]], fontsize=8.5)
    plain_axes(ax, grid_axis="x")
    titles(fig, "Most revisions are under 2%, and the big ones are columns swapped in print",
           "Every figure that changed between the first and the last report to print it. Orange: 50% or more.", CA)
    save(fig, out, "restatements")


def checks(out):
    d = query("select check_name, status from marts.mart_checks")
    labels = {"operators_add_up_to_total": "Operators add up to the total row",
              "chart_value_found_by_ocr": "My chart reading matches the OCR",
              "chart_shares_add_to_100": "Chart shares add up to 100",
              "chart_differs_from_previous_quarter": "Chart differs from last quarter's"}
    fig, ax = plt.subplots(figsize=(10, 3.7))
    fig.subplots_adjust(left=0.27, right=0.98, top=0.8, bottom=0.08)
    per_row, y = 60, 0
    order = ["operators_add_up_to_total", "chart_value_found_by_ocr", "chart_shares_add_to_100",
             "chart_differs_from_previous_quarter"]
    for name in order:
        g = d[d["check_name"] == name].sort_values("status", ascending=False)
        for i, s in enumerate(g["status"]):
            ax.add_patch(plt.Rectangle((i % per_row, -(y + i // per_row)), 0.82, 0.82,
                                       color=BLUE if s == "pass" else ORANGE, linewidth=0))
        ax.text(-1.2, -y + 0.4, labels[name], ha="right", va="center", fontsize=9.5)
        ax.text(-1.2, -y - 0.6, f"{(g['status'] == 'pass').sum()} of {len(g)} pass", ha="right", va="center",
                fontsize=8.5, color=INK_2)
        y += max((len(g) - 1) // per_row + 1, 2) + 0.9
    ax.set_xlim(-0.5, per_row + 0.5)
    ax.set_ylim(-y + 0.6, 1.2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.legend(handles=[Patch(color=BLUE, label="Passed"), Patch(color=ORANGE, label="Failed, explained in the repo")],
              loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, frameon=False)
    n_fail = (d["status"] != "pass").sum()
    titles(fig, f"{len(d) - n_fail} of {len(d)} checks pass, and each of the {n_fail} failures has a known cause",
           "", CA)
    save(fig, out, "checks")


def lineage(out):
    """Where each quarter's numbers come from: text tables, the summary table, my reading of charts, or nowhere."""
    qs = pd.date_range("2010-03-31", "2026-06-30", freq="QE")
    rows = {}
    s = query("select market, as_of, source from marts.mart_market_shares")
    for m, label in [("sim", "SIMs by operator"), ("mobile_money", "Mobile money by provider"),
                     ("broadband", "Broadband by operator")]:
        g = s[s["market"] == m]
        rows[label] = {a: (1 if src == "subscriptions table" else 3) for a, src in zip(g["as_of"], g["source"])}
    t = query("""select as_of, family from intermediate.int_ca__latest_values
                 where entity = 'Total' and measure in ('total', 'subscriptions', 'sim_subscriptions',
                       'mobile_money_subscriptions')""")
    rows["Market totals"] = {}
    for a, f in zip(t["as_of"], t["family"]):
        rows["Market totals"][a] = min(rows["Market totals"].get(a, 9), 2 if f == "summary" else 1)
    v = query("select as_of from marts.mart_value_per_user where provider = 'All providers'")
    rows["Value of transfers"] = {a: 1 for a in v["as_of"]}
    dv = query("select as_of from marts.mart_market_totals where smartphones is not null")
    rows["Smartphones"] = {a: 2 for a in dv["as_of"]}
    names = list(rows)
    grid = np.zeros((len(names), len(qs)))
    for i, n in enumerate(names):
        for j, q in enumerate(qs):
            grid[i, j] = rows[n].get(q, 0)
    fig, ax = plt.subplots(figsize=(10.5, 3.9))
    fig.subplots_adjust(left=0.2, right=0.98, top=0.72, bottom=0.17)
    cmap = ListedColormap(["#f1f1ef", BLUE, LIGHT, ORANGE])
    ax.pcolormesh(grid, cmap=cmap, vmin=0, vmax=3, edgecolors="white", linewidth=1.2)
    ax.invert_yaxis()
    ax.tick_params(which="both", length=0)
    ax.set_yticks(np.arange(len(names)) + 0.5, names)
    year_ticks(ax, qs, 2)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.legend(handles=[Patch(color=BLUE, label="Text table"), Patch(color=LIGHT, label="Summary table"),
                       Patch(color=ORANGE, label="Read off a chart"), Patch(color="#f1f1ef", label="Not published")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4, frameon=False, fontsize=9)
    titles(fig, "After 2022 the operator figures only exist as labels on charts", "", CA)
    save(fig, out, "lineage")


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/charts")
    out.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[2:])
    for f in [money_share_eras, airtel_index, net_additions, share_dumbbell, sim_history, concentration, p2p_real,
              p2p_index, devices, agents, repeated_values, restatements, checks, lineage]:
        if not only or f.__name__ in only:
            f(out)
            print("drew", f.__name__)


if __name__ == "__main__":
    main()
