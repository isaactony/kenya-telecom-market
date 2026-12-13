-- Shares computed from tables add up to 100 by construction. Shares read from charts are rounded to one
-- decimal, so up to five of them can miss 100 by a few tenths. A chart with a label missing (Airtel Money
-- in June 2023) cannot add up and is checked in mart_checks instead.
select s.as_of, s.market, sum(s.share_pct) as total
from {{ ref('mart_market_shares') }} s
where not exists (
    select 1 from {{ ref('ca_chart_shares') }} c
    join {{ ref('stg_ca__reports') }} r using (report)
    where c.share_pct is null and r.period_end = s.as_of and c.market = s.market
)
group by 1, 2
having abs(sum(s.share_pct) - 100) > 0.3
