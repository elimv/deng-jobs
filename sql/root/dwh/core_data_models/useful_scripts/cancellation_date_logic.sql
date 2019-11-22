SELECT 
a.*

FROM
(
select 
inquiry_id,
CASE WHEN LAG(inquiry_status,1) OVER (PARTITION BY inquiry_id ORDER BY updated_timestamp ASC) = 'booked' AND inquiry_status = 'dead' THEN to_date(updated_timestamp) END AS cancellation_date

from 
dwh.core_data_models.fact_inquiry_reservations
) a

LEFT JOIN 
prod_repl.flatbook.booking_modifications b 
ON
a.inquiry_id = b.source_inquiry_id

WHERE
a.cancellation_date IS NOT NULL
AND
(lower(b.type) not like '%relocation%'
OR
lower(b.type) IS NULL)