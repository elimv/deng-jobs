SELECT
i.id as inquiry_id,
i.unit_id,
u.building_ref,
u.city_id,
u.city,
u.building_id,
u.building_name,
u.country_code as country,
r.id as ota_id,
i.external_booking_id,
CASE WHEN lower(r.name) = 'booking' THEN 'booking.com' ELSE r.name END AS ota_channel
FROM
prod_repl.flatbook.inquiries i
LEFT JOIN
prod_repl.core_data_models.dim_unit u
ON
i.unit_id = u.id
LEFT JOIN
prod_repl.flatbook.rental_sites r
on
i.rental_site_id = r.id
WHERE
  r.id != 20
  AND
  r.id != 9
  AND
  external_booking_id IS NOT NULL
  AND
  external_booking_id != ''
  GROUP BY 1,2,3,4,5,6,7,8,9,10,11

