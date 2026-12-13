-- One row per report. The Authority's financial year runs July to June, so Q1 ends in September and Q4 in
-- June of the following calendar year. The one combined report (Q3 and Q4 of 2010/11) is dated by its
-- later quarter, which is the quarter its tables lead with.
with parsed as (
    select
        file as report,
        url,
        bytes::bigint as bytes,
        sha256,
        substring(file from 'ca_(\d{4})-')::int as fy_start,
        substring(file from '_Q(\d)(?:-\d)?\.pdf')::int as first_quarter,
        coalesce(substring(file from '_Q\d-(\d)\.pdf')::int, substring(file from '_Q(\d)\.pdf')::int) as fiscal_quarter
    from {{ source('raw', 'ca_reports') }}
)

select
    report,
    fy_start || '/' || right((fy_start + 1)::text, 2) as fiscal_year,
    fiscal_quarter,
    first_quarter <> fiscal_quarter as is_combined,
    (make_date(fy_start, 7, 1) + make_interval(months => 3 * fiscal_quarter) - interval '1 day')::date as period_end,
    url,
    bytes,
    sha256
from parsed
