-- Provider and operator figures that are identical, to the unit, to the same figure a quarter earlier.
-- With counts in the hundreds of thousands that almost never happens by chance: it is a provisional
-- number carried forward because the operator did not file. The table marks most of them with an asterisk.
with provider_values as (
    select family, entity, measure, as_of, value, source_report
    from {{ ref('int_ca__latest_values') }}
    where family in ('subscriptions', 'mobile_money') and entity <> 'Total' and value >= 1000
      and measure <> 'share_pct'
),

with_previous as (
    select
        *,
        lag(value) over w as previous_value,
        lag(as_of) over w as previous_as_of
    from provider_values
    window w as (partition by family, entity, measure order by as_of)
)

select family, entity, measure, as_of, value, previous_as_of, source_report
from with_previous
where value = previous_value
  and previous_as_of = (date_trunc('quarter', as_of) - interval '1 day')::date
