-- What each table row is about. Entity rows (one operator or provider per row) need the operator's name,
-- measure rows (one indicator per row) need the indicator.
--
-- Names wrap in these PDFs, so several pieces of text are tried in turn and the first that matches a
-- pattern wins:
--   1. the row's own label ("Safaricom PLC")
--   2. the line directly above ("Airtel Networks" over "Limited  14,575,603 ...")
--   3. the label joined to the lines below it ("Mobile" + "Pay", "Active Registered" + "Mobile Money" +
--      "Subscriptions")
--   4. the line directly below
--   5. the label of the data row on the line just above, when that row holds fewer numbers. This is the
--      case where a row's variation sits on the name line and the figures on the next line.
-- In tables with one indicator per row (the summary tables, the newer mobile money tables) a wrapped name
-- continues under its numbers ("Total value of" / "Deposits in Kshs"), so there the text below is tried
-- before the line above (order 1, 3, 4, 2, 5).
-- A row that is only a stray variation figure can pick up a wrong name this way, but variation columns
-- are never used. Rows listed in ca_row_fixes are dropped.
with rows as (
    select distinct on (row_id)
        row_id, report, table_no, family, rows_are, line, label, above, below,
        count(*) over (partition by row_id) as n_values
    from {{ ref('int_ca__table_cells') }}
),

rows_with_previous as (
    select
        r.*,
        lag(r.label) over w as previous_label,
        lag(r.line) over w as previous_line,
        lag(r.n_values) over w as previous_n_values
    from rows r
    window w as (partition by r.report, r.table_no order by r.line)
),

kept_rows as (
    select r.*
    from rows_with_previous r
    left join {{ ref('ca_row_fixes') }} f on f.report = r.report and f.line = r.line and f.action = 'drop'
    where f.report is null
),

candidates as (
    select r.row_id, r.family, r.rows_are, c.source_rank, c.text
    from kept_rows r
    cross join lateral (values
        (1, r.label),
        (case when r.rows_are = 'measure' then 2 else 3 end,
            case when r.label <> '' then r.label || ' ' || replace(r.below, ' / ', ' ') end),
        (case when r.rows_are = 'measure' then 4 else 2 end,
            (string_to_array(r.above, ' / '))[cardinality(string_to_array(r.above, ' / '))]),
        (case when r.rows_are = 'measure' then 3 else 4 end, split_part(r.below, ' / ', 1)),
        (5, case when r.previous_line >= r.line - 2 and r.previous_n_values < r.n_values then r.previous_label end)
    ) as c(source_rank, text)
    where coalesce(c.text, '') <> ''
),

entity_matches as (
    select distinct on (c.row_id) c.row_id, p.entity, c.source_rank, c.text as matched_text
    from candidates c
    join {{ ref('ca_entity_patterns') }} p on p.family = c.family and c.text ~* p.pattern
    where c.rows_are = 'entity'
    order by c.row_id, c.source_rank, p.priority
),

measure_matches as (
    select distinct on (c.row_id) c.row_id, p.measure, c.source_rank, c.text as matched_text
    from candidates c
    join {{ ref('ca_measure_patterns') }} p on p.family = c.family and replace(c.text, ' | ', ' ') ~* p.pattern
    where c.rows_are = 'measure'
    order by c.row_id, c.source_rank, p.priority
)

select
    r.row_id,
    r.report,
    r.table_no,
    r.family,
    r.rows_are,
    r.line,
    r.label,
    e.entity,
    m.measure,
    coalesce(e.source_rank, m.source_rank) as label_source_rank,
    coalesce(e.matched_text, m.matched_text) as matched_text
from kept_rows r
left join entity_matches e using (row_id)
left join measure_matches m using (row_id)
