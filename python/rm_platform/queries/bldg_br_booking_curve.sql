SELECT
  'Austin' as city,
  10 as city_id,
  718 as building_id,
  'AUS - HOBB11900' as building_ref,
  current_date as target_date,
  current_date as snapshot_date,
  '1' as br_count,
  0.123 as booking_pct
FROM {{ rmp_db }}.rm_platform.covid_booking_progress limit 1
