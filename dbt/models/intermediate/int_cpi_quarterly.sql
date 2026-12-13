-- Kenya's CPI averaged over each quarter, and rebased so the quarter in var('cpi_base_quarter') is 100.
with quarterly as (
    select
        (date_trunc('quarter', month) + interval '3 months' - interval '1 day')::date as quarter_end,
        avg(cpi) as cpi,
        count(*) as months
    from {{ ref('stg_imf__cpi_monthly') }}
    group by 1
)

select
    quarter_end,
    cpi,
    100 * cpi / (select cpi from quarterly where quarter_end = '{{ var("cpi_base_quarter") }}') as cpi_index
from quarterly
where months = 3
