{{
    config(
        materialized='incremental'
    )
}}


with dead_inquiry as (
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
COALESCE(r.referring_inquiry_id,d.inquiry_id) as inquiry_id,
COALESCE(r.id,d.inquiry_id) as new_inquiry_id,
COALESCE(r.created_at,d.event_timestamp) AS event_timestamp,
CASE WHEN d.inquiry_id is not null and r.id is null THEN 'cancellation'
     WHEN r.id is not null THEN 'relocation' END AS event_type

FROM {{source('flatbook', 'inquiries')}} i
LEFT JOIN dead_inquiry d on i.id = d.inquiry_id
LEFT JOIN (select id, referring_inquiry_id, created_at from {{source('flatbook','inquiries')}} where state = 'booked') r on i.id = r.referring_inquiry_id
WHERE d.inquiry_id is not null 
OR r.id is not null


{% if is_incremental() %}
AND
a.event_timestamp::timestamp_ntz > (select max(event_timestamp::timestamp_ntz) from {{ this }}) 
{% endif %}


