{{
    config(
        materialized='incremental'
    )
}}

WITH str_inquiries AS 

(
SELECT
str.id AS inquiry_id,
str.uniq_key AS booking_id,
str.unit_id,
CASE WHEN str.state = 'booked' AND str.check_out_time <= CURRENT_TIMESTAMP() THEN 'completed'
    ELSE str.state
    END AS booking_status,
str.updated_at:::timestamp_ntz AS update_timestamp,
'STR' AS rental_type,
to_date(updated_at) AS datestr


FROM
{{source('flatbook','inquiries')}} str


{% if is_incremental() %}

WHERE 
to_date(str.updated_at::timestamp_ntz) > (select dateadd(day, -1, max(update_timestamp::timestamp_ntz)) from {{ this }})

{% endif %}

,


ltr_inquiries AS

(
SELECT
id AS inquiry_id,
uniq_key AS booking_id,
unit_id,
state,
updated_at::timestamp_ntz AS update_timestamp,
'LTR' AS rental_type,
to_date(updated_at) AS datestr

from 
{{source('flatbook','inquiries')}} ltr

{% if is_incremental() %}

WHERE 
to_date(ltr.updated_at::timestamp_ntz) > (select dateadd(day, -1, max(update_timestamp::timestamp_ntz)) from {{ this }})

{% endif %}
)


SELECT
str.*
FROM
str_inquiries str


UNION

SELECT
ltr.*

FROM
ltr_inquiries ltr