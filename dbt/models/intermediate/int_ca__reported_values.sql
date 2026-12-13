-- Every value a report states, keyed by what it measures and the quarter it refers to. A quarter usually
-- appears in two reports (as the current quarter, then as the previous one) and sometimes in more.
--
-- Every indicator taken from the summary tables is a count in the thousands or more. Some of those
-- tables also print penetration rates or populations in millions on neighbouring lines, so summary values
-- under 1,000 are left out.
select
    c.report,
    c.report_period_end,
    c.family,
    c.as_of,
    case when c.rows_are = 'entity' then l.entity else c.column_key end as entity,
    case when c.rows_are = 'entity' then c.column_key else l.measure end as measure,
    c.value,
    c.value_text,
    c.quarters_back,
    c.page,
    c.line,
    c.col_no,
    c.table_no,
    l.matched_text as row_label
from {{ ref('int_ca__table_cells') }} c
join {{ ref('int_ca__row_labels') }} l using (row_id)
where c.column_key is not null
  and not (c.family = 'summary' and c.value < 1000)
