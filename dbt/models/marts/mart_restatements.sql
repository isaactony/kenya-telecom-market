-- Every quarter that more than one report states, with the first and the last figure given for it. A
-- quarter is normally printed as the current quarter and again, three months later, as the previous one.
with reported as (
    select family, entity, measure, as_of, report, report_period_end, value
    from {{ ref('int_ca__reported_values') }}
    where entity is not null and measure is not null and value is not null
      and measure not in ('share_pct')
),

per_report as (
    -- a report that states the same quarter twice (two tables) counts once, with its first table
    select distinct on (family, entity, measure, as_of, report) *
    from reported
    order by family, entity, measure, as_of, report
),

firsts_and_lasts as (
    select
        family, entity, measure, as_of,
        count(*) as n_reports,
        (array_agg(report order by report_period_end))[1] as first_report,
        (array_agg(value order by report_period_end))[1] as first_value,
        (array_agg(report order by report_period_end desc))[1] as last_report,
        (array_agg(value order by report_period_end desc))[1] as last_value
    from per_report
    group by 1, 2, 3, 4
    having count(*) > 1
)

select
    *,
    last_value - first_value as change,
    100 * (last_value - first_value) / nullif(first_value, 0) as change_pct,
    last_value <> first_value as was_restated
from firsts_and_lasts
