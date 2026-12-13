-- Every check run on the Authority's figures and on my own reading of its charts, one row per thing
-- checked. status is 'pass', 'explained' (failed, and ca_known_source_issues says why) or 'fail'. A test in tests/ fails the build if any row is
-- 'fail'.
with sums as (
    -- Operators (or mobile money providers) should add up to the Total row of the same table.
    select
        report, as_of, family, measure,
        sum(value) filter (where entity <> 'Total') as parts,
        max(value) filter (where entity = 'Total') as total
    from {{ ref('int_ca__reported_values') }}
    where family in ('subscriptions', 'mobile_money') and entity is not null and measure is not null
      and value is not null and measure <> 'share_pct'
    group by 1, 2, 3, 4
    having count(*) filter (where entity = 'Total') > 0 and count(*) filter (where entity <> 'Total') > 0
),

sum_checks as (
    select
        'operators_add_up_to_total' as check_name,
        s.report,
        s.as_of,
        s.family || ' / ' || s.measure as subject,
        abs(s.parts - s.total) <= greatest(2, 0.0005 * s.total) as passed,
        'parts ' || to_char(s.parts, 'FM999,999,999,999,990') || ', total ' || to_char(s.total, 'FM999,999,999,999,990') as detail,
        k.explanation
    from sums s
    left join {{ ref('ca_known_source_issues') }} k
        on k.check_name = 'operators_add_up_to_total' and k.report = s.report and k.as_of = s.as_of
        and k.family = s.family and k.measure = s.measure
),

chart_sums as (
    select
        'chart_shares_add_to_100' as check_name,
        s.report,
        r.period_end as as_of,
        s.market as subject,
        abs(sum(s.share_pct) - 100) <= 0.3 and count(*) = count(s.share_pct) as passed,
        'shares add up to ' || sum(s.share_pct)::numeric(5, 1) || ' over ' || count(s.share_pct) || ' of ' || count(*) || ' labels' as detail,
        case when count(*) <> count(s.share_pct)
            then 'One label on the chart has no value printed next to it (Airtel Money in June 2023), so the shares cannot add up.'
        end as explanation
    from {{ ref('ca_chart_shares') }} s
    join {{ ref('stg_ca__reports') }} r using (report)
    group by s.report, r.period_end, s.market
),

-- Every share read off a chart by eye should also be somewhere in the text the OCR found on that image.
ocr_checks as (
    select
        'chart_value_found_by_ocr' as check_name,
        s.report,
        r.period_end as as_of,
        s.market || ' / ' || s.entity || ' ' || to_char(s.share_pct, 'FM990.0') as subject,
        exists (
            select 1 from {{ ref('stg_ca__figure_ocr') }} o
            where o.report = s.report and o.page = s.page and o.image_no = s.image_no
              and o.text_normalised ~ ('(^|[^0-9.])' || replace(to_char(s.share_pct, 'FM990.0'), '.', '\.') || '([^0-9]|$)')
        ) as passed,
        'page ' || s.page || ', image ' || s.image_no as detail,
        k.explanation
    from {{ ref('ca_chart_shares') }} s
    join {{ ref('stg_ca__reports') }} r using (report)
    left join {{ ref('ca_known_source_issues') }} k
        on k.check_name = 'chart_value_found_by_ocr' and k.report = s.report and k.family = s.market
        and k.measure = s.entity
    where s.share_pct is not null
),

repeat_checks as (
    select
        'chart_differs_from_previous_quarter' as check_name,
        c.report,
        c.period_end as as_of,
        c.market as subject,
        false as passed,
        'identical to ' || c.previous_report || ': ' || c.shares as detail,
        'The chart repeats the previous report''s chart value for value. It is kept out of mart_market_shares, so December 2022 has no share reading.' as explanation
    from {{ ref('mart_repeated_charts') }} c
)

select
    check_name, report, as_of, subject, detail,
    case when passed then 'pass' when explanation is not null then 'explained' else 'fail' end as status,
    explanation
from (
    select * from sum_checks
    union all select * from chart_sums
    union all select * from ocr_checks
    union all select * from repeat_checks
) all_checks
