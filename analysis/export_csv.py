"""Export the article's download files from the marts. Usage: python -I analysis/export_csv.py <out dir>"""
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

EXPORTS = {
    "market_shares": """select as_of, market, entity, share_pct, source from marts.mart_market_shares order by as_of, market, share_pct desc""",
    "subscriptions_by_operator": """select as_of, market, entity, share_pct, subscriptions, market_total, method
        from marts.mart_implied_subscriptions order by as_of, market, subscriptions desc""",
    "market_totals": "select * from marts.mart_market_totals order by as_of",
    "mobile_money_providers": """select as_of, provider, subscriptions, agents, p2p_value, p2p_volume, transactions_value, deposits_value,
        subscription_share_pct, share_source, subscription_definition from marts.mart_mobile_money_providers order by as_of, provider""",
    "p2p_per_subscription": """select as_of, provider, p2p_value, subscriptions, round(p2p_per_subscription, 2) as p2p_per_subscription,
        round(cpi_index, 3) as cpi_june_2022_100, round(p2p_per_subscription_real, 2) as p2p_per_subscription_june_2022_ksh
        from marts.mart_value_per_user order by as_of, provider""",
    "market_concentration": "select * from marts.mart_market_concentration order by as_of, market",
    "checks": "select check_name, report, as_of, subject, detail, status, explanation from marts.mart_checks order by check_name, report, subject",
    "restatements": "select * from marts.mart_restatements order by family, entity, measure, as_of",
    "repeated_values": "select * from marts.mart_repeated_values order by as_of, entity, measure",
    "chart_readings": "select * from reference.ca_chart_shares order by report, market, share_pct desc",
}


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(host=os.environ["WAREHOUSE_HOST"], port=os.environ["WAREHOUSE_PORT"], dbname=os.environ["WAREHOUSE_DB"],
                         user=os.environ["WAREHOUSE_USER"], password=os.environ["WAREHOUSE_PASSWORD"]) as conn:
        for name, sql in EXPORTS.items():
            with conn.cursor() as cur, open(out / f"{name}.csv", "wb") as f:
                with cur.copy(f"copy ({sql}) to stdout with csv header") as copy:
                    for chunk in copy:
                        f.write(chunk)
            print(name, sum(1 for _ in open(out / f"{name}.csv")) - 1, "rows", (out / f"{name}.csv").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
