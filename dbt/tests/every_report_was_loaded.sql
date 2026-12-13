select count(*) from {{ ref('stg_ca__reports') }} having count(*) <> 66
