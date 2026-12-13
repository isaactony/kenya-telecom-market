-- Market share charts that repeat the previous report's chart value for value. A chart that shows
-- exactly the same five or three shares as the quarter before is far more likely a reused image than an
-- unchanged market.
with charts as (
    select
        s.report,
        r.period_end,
        s.market,
        string_agg(s.entity || '=' || coalesce(s.share_pct::text, '?'), ', ' order by s.entity) as shares
    from {{ ref('ca_chart_shares') }} s
    join {{ ref('stg_ca__reports') }} r on r.report = s.report
    group by 1, 2, 3
),

with_previous as (
    select
        *,
        lag(report) over (partition by market order by period_end) as previous_report,
        lag(period_end) over (partition by market order by period_end) as previous_period_end,
        lag(shares) over (partition by market order by period_end) as previous_shares
    from charts
)

select report, period_end, market, previous_report, shares
from with_previous
where shares = previous_shares
  and previous_period_end = (date_trunc('quarter', period_end) - interval '1 day')::date
