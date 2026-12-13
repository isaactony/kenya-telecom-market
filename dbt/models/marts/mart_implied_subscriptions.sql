-- Subscriptions per operator and provider. Up to 2022 the tables give them directly. After that the
-- reports only give each one's share on a chart and the market total in the summary table, so the count is
-- share x total, rounded to the nearest thousand because the share is only printed to one decimal place
-- (0.05 percentage points of 54 million is 27,000).
with shares as (
    select as_of, market, entity, share_pct, source
    from {{ ref('mart_market_shares') }}
    where market in ('sim', 'mobile_money')
),

totals as (
    select as_of, 'sim' as market, sim_subscriptions as total from {{ ref('mart_market_totals') }}
    union all
    select as_of, 'mobile_money', mobile_money_subscriptions from {{ ref('mart_market_totals') }}
),

reported as (
    select
        as_of,
        case family when 'subscriptions' then 'sim' else 'mobile_money' end as market,
        entity,
        value
    from {{ ref('int_ca__latest_values') }}
    where entity <> 'Total'
      and ((family = 'subscriptions' and measure = 'total') or (family = 'mobile_money' and measure = 'subscriptions'))
)

select
    s.as_of,
    s.market,
    s.entity,
    s.share_pct,
    t.total as market_total,
    coalesce(r.value, round(s.share_pct / 100 * t.total, -3)) as subscriptions,
    case when r.value is not null then 'reported' else 'share x total' end as method
from shares s
left join totals t using (as_of, market)
left join reported r using (as_of, market, entity)
where r.value is not null or t.total is not null
