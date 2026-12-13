select
    make_date(split_part(period, '-M', 1)::int, split_part(period, '-M', 2)::int, 1) as month,
    cpi::numeric as cpi
from {{ source('raw', 'imf_cpi_monthly') }}
