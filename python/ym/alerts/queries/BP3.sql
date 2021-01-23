SELECT
  u.id as unit_id,
  u.internal_ref,
  u.bedroom_count as br_count,
  u.building_ref as building_ref_adj,
  u.building_id,
  u.neighborhood,
  city,
  u.city_id,
  count(i.id) as number_of_bookings,
  min(i.check_in_dt)::date as target_date,
  datediff('day', min(i.check_in_dt)::date, max(i.check_in_dt)::date) as days_apart,
  datediff('day', current_date, min(i.check_in_dt)::date) as dba
FROM {{ prod_repl_db }}.dashboards.inquiries_derived i
LEFT JOIN {{ prod_repl_db }}.core_data_models.dim_unit u ON u.id = i.unit_id
WHERE 1=1
    and datediff('month',current_date,date_trunc('month',i.check_in_dt)) >= 4
    and datediff('day',i.booked_at, current_date) <= 7
    and corporate_sales_booking != TRUE
    and i.state != 'dead'
--    and city = '{{ city_name }}'
GROUP BY
  u.id,
  u.internal_ref,
  u.bedroom_count,
  u.building_ref,
  u.building_id,
  u.neighborhood,
  city,
  u.city_id
HAVING number_of_bookings >= 2 and days_apart <= 21
ORDER BY city