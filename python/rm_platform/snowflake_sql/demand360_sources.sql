select
	source_code,
	source,
	source_type,
	dw_load_date
from dwh.demand360.sources
where dw_load_date = (select max(dw_load_date) from dwh.demand360.sources)
