-- How much each mobile money subscription sent to other people in a quarter (person-to-person transfers),
-- in shillings of the day and in shillings of var('cpi_base_quarter'), for the market and for the two
-- largest providers. The Authority published P2P values from December 2015 to June 2022.
with market as (
    select
        v.as_of,
        'All providers' as provider,
        v.value as p2p_value,
        t.mobile_money_subscriptions as subscriptions
    from {{ ref('int_ca__latest_values') }} v
    join {{ ref('mart_market_totals') }} t using (as_of)
    where v.family = 'mobile_money' and v.entity = 'Total' and v.measure = 'p2p_value'
),

providers as (
    select as_of, provider, p2p_value, subscriptions
    from {{ ref('mart_mobile_money_providers') }}
    where provider in ('M-Pesa', 'Airtel Money') and p2p_value is not null
),

combined as (
    select * from market
    union all
    select * from providers
)

select
    c.as_of,
    c.provider,
    c.p2p_value,
    c.subscriptions,
    c.p2p_value / nullif(c.subscriptions, 0) as p2p_per_subscription,
    q.cpi_index,
    c.p2p_value / nullif(c.subscriptions, 0) * 100 / q.cpi_index as p2p_per_subscription_real,
    c.p2p_value * 100 / q.cpi_index as p2p_value_real
from combined c
join {{ ref('int_cpi_quarterly') }} q on q.quarter_end = c.as_of
where c.subscriptions is not null
