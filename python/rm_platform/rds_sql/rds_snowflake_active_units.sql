select
	unit_id,
	neighborhood,
	neighborhood_id,
	city,
	city_id,
	building_id,
	br_count,
	internal_ref,
	address,
	location_id,
	current_date as snapshot_date
from rm_platform.active_units
