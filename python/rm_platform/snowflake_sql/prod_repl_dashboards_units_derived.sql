select
	id,
	nvl(airbnb_id,0) as airbnb_id,
	internal_ref,
	br_count,
	city,
	neighborhood,
	address,
	address_adj,
	source,
	currency,
	life_status,
	nvl(sign_date,to_timestamp(to_date('1999-12-31')))::timestamp_ntz as sign_date,
	availability_start_dt,
	nvl(final_guest_ready_dt,to_timestamp(to_date('1999-12-31')))::timestamp_ntz as final_guest_ready_dt,
	nvl(bookable_at,to_date('1999-12-31')) as bookable_at,
	approx_dead_date,
	building_ref_adj
from {{ prod_repl_db }}.dashboards.units_derived