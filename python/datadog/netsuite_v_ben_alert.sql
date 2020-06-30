WITH iq_id_channel_map AS (
SELECT
	i.id,
	rs.name
FROM
	{{ database }}.flatbook.inquiries i
JOIN {{ database }}.flatbook.rental_sites rs ON
	i.rental_site_id = rs.id ),
revenue_diff AS (
SELECT
	to_date(rc.booked_at) AS booked_date,
	rc.city,
	IQ_ID_CHANNEL_MAP.NAME AS channel,
	item_type,
	ROUND(SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ben_total * dc.us_exchange_rate) ELSE rc.ben_total END), 2) AS ben_total,
	ROUND(SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ns_total * dc.us_exchange_rate) ELSE rc.ns_total END), 2) AS ns_total,
	((SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ben_total * dc.us_exchange_rate) ELSE rc.ben_total END)) - (SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ns_total * dc.us_exchange_rate) ELSE rc.ns_total END))) AS raw_diff
FROM
	{{ database }}.core_data_models.revenue_comparison rc
JOIN {{ database }}.core_data_models.dim_currency dc ON
	rc.currency_code = dc.currency_code
	AND to_date(rc.booked_at) = dc.date
JOIN iq_id_channel_map ON
	rc.INQUIRY_ID = IQ_ID_CHANNEL_MAP.id
WHERE
	to_date(rc.booked_at) = CURRENT_DATE() - INTERVAL '1 DAY'
	AND LOWER(rc.city) != 'north pole'
GROUP BY
	1,
	2,
	3,
	4)
SELECT
	rd.booked_date,
	rd.city,
	rd.ben_total,
	rd.ns_total,
	rd.channel,
	rd.item_type,
	ROUND((rd.raw_diff / CASE WHEN rd.ben_total <> 0 THEN rd.ben_total ELSE 1 END) * 100, 2) pct_diff
FROM
	revenue_diff rd
ORDER BY
	rd.booked_date DESC;