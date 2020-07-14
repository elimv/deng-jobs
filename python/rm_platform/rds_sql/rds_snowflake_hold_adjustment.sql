SELECT
  unit_id,
  target_date,
  bookable_days_t1,
  price,
  from_price,
  city_id,
  building_id,
  br_count,
  internal_ref,
  load_date
FROM rm_platform.hold_adjustment
WHERE load_date = (SELECT max(load_date) FROM rm_platform.hold_adjustment)
