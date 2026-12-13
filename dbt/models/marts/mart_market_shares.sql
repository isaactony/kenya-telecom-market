-- Market shares by quarter for three markets: SIM subscriptions, mobile money subscriptions and (from
-- 2022) mobile broadband subscriptions.
--
-- Up to early 2022 the Authority printed each operator's subscriptions in a table, and the share here is
-- the operator's count over the sum of the operators listed. From late 2022 the counts are gone and only
-- charts of shares remain, so those quarters use the shares as printed on the charts (read by hand and
-- checked against the chart's OCR text, see mart_checks).
with table_era as (
    select
        as_of,
        case family when 'subscriptions' then 'sim' else 'mobile_money' end as market,
        entity,
        value as subscriptions,
        source_report
    from {{ ref('int_ca__latest_values') }}
    where entity <> 'Total'
      and ((family = 'subscriptions' and measure = 'total')
        or (family = 'mobile_money' and measure = 'subscriptions'))
),

table_shares as (
    select
        as_of,
        market,
        entity,
        subscriptions,
        100.0 * subscriptions / nullif(sum(subscriptions) over (partition by as_of, market), 0) as share_pct,
        'subscriptions table' as source,
        source_report
    from table_era
),

chart_shares as (
    select
        r.period_end as as_of,
        s.market,
        case
            when s.market = 'mobile_money' then s.entity
            when s.entity = 'Finserve' then 'Finserve (Equitel)'
            when s.entity = 'Jamii' then 'Jamii Telecom'
            else s.entity
        end as entity,
        null::numeric as subscriptions,
        s.share_pct::numeric as share_pct,
        'market share chart' as source,
        s.report as source_report
    from {{ ref('ca_chart_shares') }} s
    join {{ ref('stg_ca__reports') }} r on r.report = s.report
    where s.share_pct is not null
),

-- The second quarter of 2022/23 reprints the first quarter's chart unchanged (see mart_checks), so it is
-- not used as a reading for December 2022.
usable_chart_shares as (
    select c.*
    from chart_shares c
    where not exists (
        select 1 from {{ ref('mart_repeated_charts') }} r
        where r.report = c.source_report and r.market = c.market
    )
)

select * from table_shares
union all
select * from usable_chart_shares
where (as_of, market) not in (select as_of, market from table_shares)
