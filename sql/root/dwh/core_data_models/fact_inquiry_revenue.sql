{{
    config(
        materialized='table'
    )
}}

SELECT
b.inquiry_id,
b.unit_id,
b.city_id,
b.city,
b.rental_site_id,
b.currency_code,
b.net_revenue_local,
b.revenue_status,
b.updated_timestamp

FROM
(
SELECT
a.*,
ROW_NUMBER() OVER (PARTITION BY inquiry_id, revenue_status ORDER BY updated_timestamp ASC) AS rn

FROM
(
SELECT
fb.inquiry_id,
u.id AS unit_id,
COALESCE(b.city_id,u.city_id) AS city_id,
c.name AS city,
i.rental_site_id,
fb.currency_code,
round(sum(fb.gross_total_local),2) AS net_revenue_local,
CASE WHEN i.inquiry_status = 'booked' THEN 'projected_revenue'
	 WHEN i.inquiry_status = 'completed' THEN 'earned_revenue' --not including cancelations at this time, as there is not a clear way to discern them
	 END AS revenue_status,
i.updated_timestamp

FROM
{{ref('fact_inquiry_bill')}} fb 

LEFT JOIN
{{ref('fact_inquiry_reservations')}} i 
ON
fb.inquiry_id = i.inquiry_id

LEFT JOIN
{{source('flatbook','units')}} u
ON
i.unit_id = u.id 

LEFT JOIN
{{source('flatbook','cities')}} c
ON
u.city_id = c.id

LEFT JOIN 
{{source('flatbook_public','buildings')}} b --buildings table not available in prod_repl.flatbook
ON
u.building_id = b.id AND lower(b._fivetran_deleted) = 'false'

WHERE
to_date(i.updated_timestamp) >= '2019-11-01' --filters for revenue as of November 1, 2019 when new RevCore rules were rolled out
AND
i.inquiry_status IN ('completed','booked')
AND
fb.invoice_state <> 'cancelled'


GROUP BY 1,2,3,4,5,6,8,9
)a
)b

WHERE
b.rn = 1

ORDER BY b.inquiry_id ASC
