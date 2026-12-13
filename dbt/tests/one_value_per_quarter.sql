select family, entity, measure, as_of, count(*)
from {{ ref('int_ca__latest_values') }}
group by 1, 2, 3, 4
having count(*) > 1
