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
round(sum(fb.gross_total_local),2) AS total_revenue,
to_date(fb.updated_timestamp) AS datestr

FROM
{{ref('core_data_models','fact_inquiry_bill')}} fb --CHANGE AFTER TESTING PHASE

LEFT JOIN
{{ref('core_data_models','fact_inquiry_reservations')}} i --CHANGE AFTER TESTING PHASE
ON
fb.inquiry_id = i.inquiry_id

LEFT JOIN
{{source('flatbook','units')}} u
ON
i.unit_id = u.id WHERE u.source_id IN (2,4)

LEFT JOIN
{{source('flatbook','cities')}} c
ON
u.city_id = c.id

LEFT JOIN 
{{source('flatbook_public','buildings')}} b --buildings table not available in prod_repl.flatbook
ON
u.building_id = b.id

{% if is_incremental() %}
WHERE
fb.updated_timestamp::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }} ) 
AND
i.updated_timestamp::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }} ) 
AND
to_date(fb.updated_timestamp) >= '2017-01-01'
AND
i.reservation_status = 'completed'
{% endif %}

GROUP BY 1,2,3,4,5,6,8