-- One row per number in a report table, with the column it sits in (worked out by extract_tables.py
-- against the table's widest row). A dash (or an underscore or en dash, which some tables use) is
-- kept as a value with no number, so column positions are not lost.
with rows as (
    select
        report,
        table_no::int as table_no,
        caption,
        header,
        page::int as page,
        line::int as line,
        coalesce(label, '') as label,
        coalesce(above, '') as above,
        coalesce(below, '') as below,
        string_to_array("values", '|') as vals,
        string_to_array(value_ends, '|')::int[] as ends,
        string_to_array(columns, '|')::int[] as cols
    from {{ source('raw', 'ca_table_rows') }}
)

select
    r.report || ':' || r.line as row_id,
    r.report,
    r.table_no,
    r.caption,
    r.header,
    r.page,
    r.line,
    r.label,
    r.above,
    r.below,
    cardinality(r.vals) as n_values,
    v.value_no::int as value_no,
    v.value_text,
    r.ends[v.value_no] as value_end,
    r.cols[v.value_no] as col_no,
    case
        when v.value_text ~ '^[-_–—]$' then null
        else nullif(regexp_replace(v.value_text, '[,''%*()]', '', 'g'), '')::numeric
    end as value
from rows r
cross join lateral unnest(r.vals) with ordinality as v(value_text, value_no)
