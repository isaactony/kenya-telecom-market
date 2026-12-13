-- Market-wide totals by quarter. Up to 2022 they come from the subscriptions and mobile money tables, after
-- that from the summary of indicators at the front of each report. Where both give a quarter the later
-- report wins, as everywhere else.
with candidates as (
    select
        as_of,
        case
            when family = 'subscriptions' and measure = 'total' then 'sim_subscriptions'
            when family = 'mobile_money' and measure = 'subscriptions' then 'mobile_money_subscriptions'
            when family = 'mobile_money' and measure = 'agents' then 'mobile_money_agents'
            when family = 'summary' then measure
        end as indicator,
        value,
        source_report
    from {{ ref('int_ca__latest_values') }}
    where entity = 'Total'
),

latest as (
    select distinct on (indicator, as_of) indicator, as_of, value, source_report
    from candidates
    where indicator is not null
    order by indicator, as_of, source_report desc
)

select
    as_of,
    max(value) filter (where indicator = 'sim_subscriptions') as sim_subscriptions,
    max(value) filter (where indicator = 'mobile_money_subscriptions') as mobile_money_subscriptions,
    max(value) filter (where indicator = 'mobile_money_agents') as mobile_money_agents,
    max(value) filter (where indicator = 'mobile_data_subscriptions') as mobile_data_subscriptions,
    max(value) filter (where indicator = 'mobile_broadband_subscriptions') as mobile_broadband_subscriptions,
    max(value) filter (where indicator = 'smartphones') as smartphones,
    max(value) filter (where indicator = 'feature_phones') as feature_phones,
    max(value) filter (where indicator = 'm2m_subscriptions') as m2m_subscriptions,
    max(value) filter (where indicator = 'population') as population
from latest
group by as_of
