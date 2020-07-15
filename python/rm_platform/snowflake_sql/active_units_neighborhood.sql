select
	unit_id,
	neighborhood,
	mega_neighborhood,
	neighborhood_id,
	city,
	city_id,
	building_id,
	br_count,
	internal_ref,
	address,
	location_id
from {{ dwh_db }}.rategain.active_units_neighborhood