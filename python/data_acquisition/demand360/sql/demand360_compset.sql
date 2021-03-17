select
	subscriber_prop_id,
	comp_set_id,
	as_of_date,
	type,
	handoff_prop_id,
	tc_prop_id,
	rubicon_prop_id,
	provider_prop_id,
	future_id,
	name,
	address,
	city,
	state,
	country,
	postal_code,
	room_count,
	group_data_indicator,
	last_update_date,
	file_ref_datetime_str,
	dw_load_date
from {{ dwh_db }}.demand360.compset
where dw_load_date = (select max(dw_load_date) from {{ dwh_db }}.demand360.compset)


