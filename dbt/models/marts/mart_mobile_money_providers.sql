-- Mobile money by provider and quarter: subscriptions, agents and the value of transfers, as each quarter's
-- latest report gives them, with the provider's share of subscriptions.
--
-- What counts as a subscription changed over the years, and the column heading changed with it:
-- "Subscriptions" up to the end of 2017, "Active Subscriptions" from March 2018 and "Active Registered"
-- from December 2019. Airtel Money's count is the one that moves most when the definition does.
with values_by_provider as (
    select
        as_of,
        entity as provider,
        max(value) filter (where measure = 'subscriptions') as subscriptions,
        max(value) filter (where measure = 'agents') as agents,
        max(value) filter (where measure = 'p2p_value') as p2p_value,
        max(value) filter (where measure = 'p2p_volume') as p2p_volume,
        max(value) filter (where measure = 'transactions_value') as transactions_value,
        max(value) filter (where measure = 'deposits_value') as deposits_value
    from {{ ref('int_ca__latest_values') }}
    where family = 'mobile_money' and entity <> 'Total'
    group by 1, 2
),

shares as (
    select as_of, entity as provider, share_pct, source
    from {{ ref('mart_market_shares') }}
    where market = 'mobile_money'
)

select
    coalesce(v.as_of, s.as_of) as as_of,
    coalesce(v.provider, s.provider) as provider,
    v.subscriptions,
    v.agents,
    v.p2p_value,
    v.p2p_volume,
    v.transactions_value,
    v.deposits_value,
    s.share_pct as subscription_share_pct,
    s.source as share_source,
    case
        when coalesce(v.as_of, s.as_of) < '2018-03-31' then 'Subscriptions'
        when coalesce(v.as_of, s.as_of) < '2019-12-31' then 'Active subscriptions'
        when coalesce(v.as_of, s.as_of) < '2022-06-30' then 'Active registered subscriptions'
        else 'Subscriptions (share chart)'
    end as subscription_definition
from values_by_provider v
full join shares s on s.as_of = v.as_of and s.provider = v.provider
