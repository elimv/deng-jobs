{{
    config(
        materialized='incremental'
    )
}}


WITH str_inquiries AS 

(
SELECT
str.id AS inquiry_id,
str.created_at AS create_timestamp,
str.account_id AS guest_acct_id,
str.unit_id,
u.city_id,
c.name AS city_name,
c.country,
u.latitude,
u.longitude,
c.timezone,
COALESCE(str.quote_currency,c.currency) AS currency,
COALESCE(str.final_gross_price,0) AS gross_booking_amt_local,
str.check_in_dt AS checkin_date,
str.check_out_dt AS checkout_date,
str.uniq_key AS booking_id,
str.booked_at AS booked_at,
str.updated_at AS update_timestamp,
'STR' AS rental_type,
to_date(str.updated_at) AS datestr

FROM
{{source('flatbook','inquiries')}} str

LEFT JOIN
{{source('flatbook','units')}} u
ON
str.unit_id = u.id

LEFT JOIN
{{source('flatbook','cities')}} c
ON
u.city_id = c.id

{% if is_incremental() %}

WHERE 
to_date(str.updated_at::timestamp_ntz) > (select dateadd(day, -1, max(update_timestamp::timestamp_ntz)) from {{ this }})

{% endif %}
) 
,

ltr_inquiries AS 

(
SELECT
ltr.id AS inquiry_id,
ltr.created_at AS create_timestamp,
ltr.account_id AS guest_acct_id,
ltr.unit_id,
c.id AS city_id,
ltr.city AS city_name,
c.country,
u.latitude,
u.longitude,
c.timezone,
COALESCE(ltr.currency,c.currency) AS currency,
COALESCE(ltr.rent_paid,0) AS gross_booking_amt_local,
to_date(ltr.start_dt) AS checkin_date,
to_date(ltr.end_dt) AS checkout_date,
ltr.uniq_key AS booking_id,
ltr.created_at AS booked_at,
ltr.updated_at AS update_timestamp,
'LTR' AS rental_type,
to_date(ltr.updated_at) AS datestr

FROM
{{source('flatbook','lease_inquiries')}} ltr

LEFT JOIN
{{source('flatbook','cities')}} c
ON
ltr.city = c.name

LEFT JOIN
{{source('flatbook','units')}} u
ON
u.id = ltr.unit_id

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

