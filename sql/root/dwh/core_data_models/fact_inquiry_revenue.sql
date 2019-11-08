{{
    config(
        materialized='incremental',
        unique_key='inquiry_id',
        partition_by=['datestr']
    )
}}

SELECT
fb.inquiry_id,
u.id AS unit_id,
COALESCE(b.city_id,u.city_id) AS city_id,
c.name AS city,
i.rental_site_id,
fb.currency_code,
round(sum(fb.gross_total_local),2) AS total_revenue_local,
CASE WHEN i.inquiry_status = 'booked' THEN 'projected_revenue'
	 WHEN i.inquiry_status = 'completed' THEN 'earned_revenue' --not including cancelations at this time, as there is not a clear way to discern them
	 END AS revenue_status,
to_date(i.datestr) AS datestr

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
to_date(i.datestr) >= '2019-11-01'
AND
i.inquiry_status IN ('completed','booked')

{% if is_incremental() %}
AND
fb.updated_timestamp::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ref('fact_inquiry_bill')}}) 
AND
i.updated_timestamp::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ref('fact_inquiry_reservations')}}) 
{% endif %}

GROUP BY 1,2,3,4,5,6,8,9