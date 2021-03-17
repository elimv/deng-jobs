select
	source_code,
	source,
	source_type,
	dw_load_date
from {{ dwh_db }}.demand360.sources
where dw_load_date = (select max(dw_load_date) from {{ dwh_db }}.demand360.sources)
