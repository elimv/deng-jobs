SELECT

a.booked_date,
a.city,
a.ben_total,
a.ns_total,
ROUND((a.raw_diff/CASE WHEN a.ben_total <>0 THEN a.ben_total ELSE 1 END) *100,2) pct_diff

FROM

(
SELECT 
to_date(rc.booked_at) AS booked_date,
rc.city,
ROUND(SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ben_total * dc.us_exchange_rate) ELSE rc.ben_total END),2) AS ben_total,
ROUND(SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ns_total * dc.us_exchange_rate) ELSE rc.ns_total END),2) AS ns_total,
((SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ben_total * dc.us_exchange_rate) ELSE rc.ben_total END)) - (SUM(CASE WHEN rc.currency_code != 'USD' THEN (rc.ns_total * dc.us_exchange_rate) ELSE rc.ns_total END))) AS raw_diff

FROM 
dwh.core_data_models.revenue_comparison rc
JOIN
dwh.core_data_models.dim_currency dc
ON
rc.currency_code = dc.currency_code
AND
to_date(rc.booked_at) = dc.date

WHERE
to_date(rc.booked_at) = CURRENT_DATE() - INTERVAL '1 DAY'
AND
lower(rc.city) != 'north pole'

GROUP BY 1,2
) a

ORDER BY 
a.booked_date DESC