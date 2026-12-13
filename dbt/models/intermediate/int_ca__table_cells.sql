-- Every number in the tables listed in ca_table_layouts, with what its column means. The layout seed says,
-- column by column, what each table holds and how many quarters before the report's own quarter it refers
-- to ("total@1" is the total for the previous quarter, "-" is a column that is not used, such as a
-- percentage change).
with layouts as (
    select
        l.report,
        l.table_no,
        l.family,
        l.rows_are,
        c.col_no::int as col_no,
        case when c.token = '-' then null else split_part(c.token, '@', 1) end as column_key,
        case when c.token = '-' then null else split_part(c.token, '@', 2)::int end as quarters_back
    from {{ ref('ca_table_layouts') }} l
    cross join lateral unnest(string_to_array(l.columns, '|')) with ordinality as c(token, col_no)
),

tables as (
    select distinct report, table_no, family, rows_are from layouts
)

select
    v.row_id,
    v.report,
    rep.period_end as report_period_end,
    v.table_no,
    t.family,
    t.rows_are,
    v.page,
    v.line,
    v.label,
    v.above,
    v.below,
    v.value_no,
    v.col_no,
    v.value_text,
    v.value,
    l.column_key,
    l.quarters_back,
    (date_trunc('quarter', rep.period_end) - make_interval(months => 3 * l.quarters_back)
        + interval '3 months' - interval '1 day')::date as as_of
from {{ ref('stg_ca__table_values') }} v
join tables t using (report, table_no)
join {{ ref('stg_ca__reports') }} rep using (report)
left join layouts l on l.report = v.report and l.table_no = v.table_no and l.col_no = v.col_no
