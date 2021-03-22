select
	property_id,
	start_date,
	end_date,
	nvl(capacity,0) as capacity,
	file_ref_datetime_str,
	dw_load_date
from {{ dwh_db }}.demand360.capacity
where dw_load_date = (select max(dw_load_date) from {{ dwh_db }}.demand360.capacity)


