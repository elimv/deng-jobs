select
	city,
	city_id,
	comp_set_id,
	target_date,
	total_rooms,
	units_occupied,
	load_date
from demand360.d360_occupancy
where load_date = (select max(load_date) from demand360.d360_occupancy)
