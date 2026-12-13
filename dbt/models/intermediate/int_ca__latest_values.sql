-- One value per thing measured and quarter: the figure from the latest report that states it. Most
-- quarters are printed twice (as the current quarter, then as the previous one), and the second printing
-- carries any correction. How often that changes the number is in mart_restatements.
with reported as (
    select *
    from {{ ref('int_ca__reported_values') }}
    where entity is not null and measure is not null and value is not null
),

ranked as (
    select
        *,
        row_number() over (
            partition by family, entity, measure, as_of
            order by report_period_end desc, quarters_back, table_no desc, line
        ) as recency_rank,
        dense_rank() over (partition by family, entity, measure, as_of order by report)
            + dense_rank() over (partition by family, entity, measure, as_of order by report desc) - 1 as n_reports
    from reported
)

select
    family,
    entity,
    measure,
    as_of,
    value,
    report as source_report,
    page as source_page,
    line as source_line,
    n_reports
from ranked
where recency_rank = 1
