select
	target_date,
	unit_id,
	building_id,
	neighborhood,
	neighborhood_id,
	city,
	city_id,
	br_count,
	internal_ref,
	inquiries_id,
	internal_holds_id,
	lease_inquiries_id,
	internal_inquiry,
	day_available,
	day_booked,
	snapshot_date
from rm_platform.occupancy_snapshots
where snapshot_date = (select max(snapshot_date) from rm_platform.occupancy_snapshots)
