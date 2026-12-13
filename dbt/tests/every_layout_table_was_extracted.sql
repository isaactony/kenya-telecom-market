-- Each table named in ca_table_layouts must have been found in its report. A table that silently
-- disappears (a caption the extractor no longer recognises) would otherwise just leave a gap.
select l.report, l.table_no
from {{ ref('ca_table_layouts') }} l
left join (select distinct report, table_no from {{ ref('stg_ca__table_values') }}) v using (report, table_no)
where v.report is null
