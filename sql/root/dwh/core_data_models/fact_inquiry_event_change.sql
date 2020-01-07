{{
    config(
        materialized='incremental'
    )
}}

SELECT 
a.inquiry_id,
b.new_inquiry_id,
COALESCE(b.created_at,a.event_timestamp) AS event_timestamp,
CASE WHEN b.type ilike '%cancellation%' THEN 'cancellation' 
     WHEN b.type IS NULL then 'cancellation'
     WHEN b.type ilike '%relocation%' THEN 'relocation'
     END AS event_type

FROM
(
SELECT
inquiry_id,
CASE WHEN LAG(inquiry_status,1) OVER (PARTITION BY inquiry_id ORDER BY updated_timestamp ASC) = 'booked' AND inquiry_status = 'dead' THEN updated_timestamp END AS event_timestamp

FROM
{{ref('fact_inquiry_reservations')}}
) a

LEFT JOIN 
{{source('flatbook', 'booking_modifications')}} b 
ON
a.inquiry_id = b.source_inquiry_id

WHERE
a.event_timestamp IS NOT NULL
AND
a.event_timestamp >= '2019-11-01'
AND
(b.type ilike '%relocation%'
OR
b.type ilike '%cancellation%'
OR
b.type IS NULL)

{% if is_incremental() %}
AND
a.event_timestamp::timestamp_ntz > (select max(event_timestamp::timestamp_ntz) from {{ this }}) 
{% endif %}


