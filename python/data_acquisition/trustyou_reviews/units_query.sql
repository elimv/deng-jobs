SELECT
u.id AS unit_id,
COALESCE(b.address,u.address) AS unit_address,
urls.source AS source,
urls.url

FROM
prod_repl.flatbook.units u

LEFT JOIN
prod_repl.flatbook_public.buildings b
ON 
u.building_id = b.id

JOIN
(SELECT
unit_id,
CASE WHEN r.name = 'Booking' THEN 'Booking.com'
     WHEN r.name = 'Homeaway' THEN 'homeaway.com'
     ELSE r.name
END AS source,
unl.url AS url

FROM
prod_repl.flatbook.unit_listings unl

LEFT JOIN
prod_repl.flatbook.rental_sites r 
ON
unl.rental_site_id = r.id

UNION

SELECT
b.unit_id,
b.source,
SUBSTRING(b.url_second_trim,0,LENGTH(b.url_second_trim)-1) AS url
FROM
(
SELECT
a.unit_id,
a.source,
SPLIT_PART(a.url_first_trim,',',1) AS url_second_trim
FROM
(
SELECT
unit_id,
CASE WHEN channel_name = 'trip_advisor' THEN 'TripAdvisor'
     WHEN channel_name = 'airbnb' THEN 'Airbnb'
     WHEN channel_name = 'expedia' THEN 'Expedia'
     WHEN channel_name = 'homeaway' THEN 'homeaway.com'
     WHEN channel_name = 'bookingcom' THEN 'Booking.com'
     ELSE channel_name
END AS source,
SUBSTRING(urls,10) as url_first_trim

FROM prod_repl.flatbook.ota_channels

WHERE
urls IS NOT NULL
AND
LENGTH(urls)>31
)a
)b
WHERE
LENGTH(SUBSTRING(b.url_second_trim,0,LENGTH(b.url_second_trim)-1)) > 2
)urls

ON u.id = urls.unit_id

WHERE 
urls.source IS NOT NULL
AND
urls.source in ('TripAdvisor','Airbnb','Expedia','homeaway.com','Booking.com')
