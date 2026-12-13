-- Every explanation in ca_known_source_issues must still match a failed check. One that no longer
-- matches anything is stale and should be removed.
select k.*
from {{ ref('ca_known_source_issues') }} k
where not exists (
    select 1 from {{ ref('mart_checks') }} c
    where c.status = 'explained' and c.check_name = k.check_name and c.report = k.report
      and c.explanation = k.explanation
)
