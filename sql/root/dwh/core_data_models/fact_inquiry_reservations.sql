{{
    config(
        materialized='incremental',
        partition_by=['datestr']
    )
}}


WITH str_inquiries AS 

(
SELECT
str.id AS inquiry_id,
str.created_at AS create_timestamp,
str.account_id AS guest_acct_id,
COALESCE(str.unit_id,u.id) AS unit_id,
COALESCE(b.city_id,u.city_id) AS city_id,
c.name AS city,
COALESCE(c.country,b.country) AS country,
COALESCE(c.timezone,b.timezone) AS timezone,
COALESCE(str.quote_currency,c.currency) AS currency_code,
str.check_in_dt AS checkin_date,
str.check_out_dt AS checkout_date,
str.uniq_key AS booking_id,
str.booked_at AS booked_at,
str.updated_at AS updated_timestamp,
CASE WHEN str.state = 'booked' AND str.check_out_time <= CURRENT_TIMESTAMP() THEN 'completed'
    ELSE str.state
    END AS inquiry_status,
str.rental_site_id,
r.name AS rental_site_name,
CASE WHEN lower(str.type) = 'corporateinquiry' THEN 'LTR'
	 WHEN lower(str.type) = 'partnerinquiry' THEN 'partner_inquiry'	
	 WHEN lower(str.type) = 'employeeinquiry' THEN 'employee_inquiry'	
     ELSE 'STR' 	
     END AS inquiry_type,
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

LEFT JOIN 
{{source('flatbook_public', 'buildings')}} b --buildings table not available in prod_repl.flatbook
ON
u.building_id = b.id

LEFT JOIN 
{{source('flatbook', 'rental_sites')}} r
ON
str.rental_site_id = r.id

{% if is_incremental() %}
WHERE 
str.updated_at::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }}) 
AND 
to_date(str.updated_at::timestamp_ntz) >= '2017-01-01'  --hard coding date to exclude historical data with sparse completeness
{% endif %}
) 
,

ltr_inquiries AS 

(
SELECT
ltr.id AS inquiry_id,
ltr.created_at AS create_timestamp,
ltr.account_id AS guest_acct_id,
COALESCE(ltr.unit_id,u.id) AS unit_id,
COALESCE(b.city_id,u.city_id) AS city_id,
COALESCE(c.name,ltr.city) AS city,
COALESCE(c.country,b.country) AS country,
COALESCE(c.timezone,b.timezone) AS timezone,
COALESCE(ltr.currency,c.currency) AS currency_code,
to_date(ltr.start_dt) AS checkin_date,
to_date(ltr.end_dt) AS checkout_date,
ltr.uniq_key AS booking_id,
ltr.created_at AS booked_at,
ltr.updated_at AS updated_timestamp,
ltr.state AS inquiry_status,
ltr.rental_site_id,
r.name AS rental_site_name,
'LTR' AS inquiry_type,
to_date(ltr.updated_at) AS datestr

FROM
{{source('flatbook','lease_inquiries')}} ltr

LEFT JOIN
{{source('flatbook','units')}} u
ON
u.id = ltr.unit_id 

LEFT JOIN
{{source('flatbook','cities')}} c
ON
ltr.city = c.name

LEFT JOIN 
{{source('flatbook_public', 'buildings')}} b --buildings table not available in prod_repl.flatbook
ON
u.building_id = b.id

LEFT JOIN
{{source('flatbook', 'rental_sites')}} r
ON
ltr.rental_site_id = r.id

{% if is_incremental() %}
WHERE 
ltr.updated_at::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }}) 
AND 
to_date(ltr.updated_at::timestamp_ntz) >= '2017-01-01'  --hard coding date to exclude historical data with sparse completeness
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