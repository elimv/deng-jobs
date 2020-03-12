{{
    config(
        materialized='incremental'
    )
}}

WITH recent as (
	SELECT
	inquiry_id,
	CASE WHEN LAG(inquiry_status,1) OVER (PARTITION BY inquiry_id ORDER BY updated_timestamp ASC) in ('booked', 'on_hold','inquiry') AND inquiry_status = 'dead' THEN updated_timestamp END AS event_timestamp
	
	FROM
	{{ref('fact_inquiry_reservations')}}
    WHERE booked_at is not null),

historical as (
	SELECT auditable_id as inquiry_id, 
	max(audits.created_at) as event_timestamp
    
    FROM {{ source('flatbook', 'audits') }}
     JOIN  (SELECT * from {{source('flatbook', 'inquiries')}} WHERE booked_at is not null) i on i.id = audits.auditable_id
    
    WHERE auditable_type = 'Inquiry'
        AND i.state = 'dead'
        AND audits.audited_changes LIKE '%%state%%'
        AND audits.audited_changes LIKE '%%dead%%'
    GROUP BY 1
)

SELECT 
a.inquiry_id,
b.new_inquiry_id,
COALESCE(b.created_at,a.event_timestamp) AS event_timestamp,
CASE WHEN b.type ilike '%cancellation%' THEN 'cancellation' 
     WHEN b.type IS NULL then 'cancellation'
     WHEN b.type ilike '%relocation%' THEN 'relocation'
     END AS event_type

FROM (
SELECT * FROM recent 
	WHERE event_timestamp IS NOT NULL
	AND event_timestamp >= '2019-11-01'

	UNION

SELECT * FROM historical) a

LEFT JOIN 
{{source('flatbook', 'booking_modifications')}} b 
ON
a.inquiry_id = b.source_inquiry_id

WHERE
(b.type ilike '%relocation%'
OR
b.type ilike '%cancellation%'
OR
b.type IS NULL)

{% if is_incremental() %}
AND
a.event_timestamp::timestamp_ntz > (select max(event_timestamp::timestamp_ntz) from {{ this }}) 
{% endif %}


