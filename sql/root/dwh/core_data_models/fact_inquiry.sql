{{
    config(
        materialized='table'
    )
}}

with dead_inquiry as (
	SELECT auditable_id as inquiry_id, 
	max(audits.created_at) as dead_date
    
    FROM {{ source('flatbook', 'audits') }}
     JOIN  {{source('flatbook', 'inquiries')}} i on i.id = audits.auditable_id
    
    WHERE auditable_type = 'Inquiry'
        AND i.state = 'dead'
        AND audits.audited_changes LIKE '%%state%%'
        AND audits.audited_changes LIKE '%%dead%%'
    GROUP BY 1
),

str_inquiries AS 

(
SELECT
str.id AS inquiry_id,
str.inquiry_dt,
str.created_at,
str.account_id AS guest_account_id,
COALESCE(str.unit_id,u.id) AS unit_id,
COALESCE(b.city_id,u.city_id) AS city_id,
c.name AS city,
COALESCE(c.country,b.country) AS country,
COALESCE(c.timezone,b.timezone) AS timezone,
COALESCE(str.quote_currency,c.currency) AS currency_code,
str.check_in_dt,
str.check_out_dt,
datediff('day',str.check_in_dt,str.check_out_dt) as length_of_stay,
str.uniq_key AS booking_id,
str.booked_at AS booked_at,
str.updated_at AS updated_at,
di.dead_date as cancelled_date,
str.state,
str.state as state_derived,
str.rental_site_id,
r.name AS rental_site_name,
str.source as booking_mode,
CASE WHEN COALESCE(str.type, 'GuestInquiry') = '' then 'GuestInquiry'
     ELSE COALESCE(str.type, 'GuestInquiry') END AS inquiry_type,
'inquiries' AS table_source,
row_number() over (partition by unit_id,concat(check_in_dt, check_out_dt), str.state order by str.updated_at desc) as row_num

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
u.building_id = b.id AND lower(b._fivetran_deleted) = 'false'

LEFT JOIN 
{{source('flatbook', 'rental_sites')}} r
ON
str.rental_site_id = r.id

LEFT JOIN dead_inquiry di 
ON
di.inquiry_id=str.id

{% if is_incremental() %}
WHERE
str.updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }}) 
{% endif %}
) 
,

ltr_inquiries AS 

(
SELECT
ltr.id AS inquiry_id,
ltr.signed_dt as inquiry_dt,
ltr.created_at,
ltr.account_id AS guest_account_id,
COALESCE(ltr.unit_id,u.id) AS unit_id,
COALESCE(b.city_id,u.city_id) AS city_id,
COALESCE(c.name,ltr.city) AS city,
COALESCE(c.country,b.country) AS country,
COALESCE(c.timezone,b.timezone) AS timezone,
COALESCE(ltr.currency,c.currency) AS currency_code,
ltr.start_dt AS check_in_dt,
ltr.end_dt AS check_out_dt,
datediff('day',ltr.start_dt,ltr.end_dt) as length_of_stay,
ltr.uniq_key AS booking_id,
ltr.created_at AS booked_at,
ltr.updated_at AS updated_at,
null as cancelled_date,
ltr.state,
CASE WHEN ltr.state in ('rented', 'completed') then 'booked'
     WHEN ltr.state in ('pending') then 'on_hold'
     ELSE ltr.state end as state_derived,
ltr.rental_site_id,
r.name AS rental_site_name,
ltr.booking_mode,
ltr.category AS inquiry_type,
'lease_inquiries' AS table_source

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
u.building_id = b.id AND lower(b._fivetran_deleted) = 'false'

LEFT JOIN
{{source('flatbook', 'rental_sites')}} r
ON
ltr.rental_site_id = r.id

LEFT JOIN 
{{source('netsuite','master_lease')}} ml 
ON
ltr.id = case when len(ml.master_lease_name)>4 and len(regexp_substr(ml.master_lease_name,'/.*$'))=6 then substr(regexp_substr(ml.master_lease_name,'/.*$'),3,4)
      when len(ml.master_lease_name)=4 then ml.master_lease_name 
      else null end::number

WHERE ltr.id <> 8744 --open asana task to resolve this.  It's an error from a hotel takeover data migration.

{% if is_incremental() %}
AND
ltr.updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }}) 
{% endif %}

),

base as (
SELECT
str.inquiry_id,
str.inquiry_dt,
str.created_at,
str.guest_account_id,
str.unit_id,
str.city_id,
str.city,
str.country,
str.timezone,
str.currency_code,
str.check_in_dt,
str.check_out_dt,
str.length_of_stay,
str.booking_id,
str.booked_at,
str.updated_at,
str.cancelled_date,
str.state,
str.state_derived,
str.rental_site_id,
str.rental_site_name,
str.booking_mode,
str.inquiry_type,
str.table_source
FROM
str_inquiries str
where (str.row_num=1 and str.state = 'booked')
  OR str.state <> 'booked'


UNION

SELECT
ltr.*

FROM
ltr_inquiries ltr),

revenue as (
SELECT
inquiry_id
,table_source
,sum(case when item_type != 'Combined' and item_type not ilike '%tax%' and item_type not in ('VAT'
,'GST'
,'City'
,'Exempt'
,'County'
,'State'
,'HST'
,'PST'
,'cleaning revenue') and item_type not ilike '%cleaning%' then charge_local else 0 end) as total_local
,sum(case when item_type = 'Combined' or item_type ilike '%tax%' or item_type in ('VAT'
,'GST'
,'City'
,'Exempt'
,'County'
,'State'
,'HST'
,'PST') then charge_local else 0 end) as taxes_local
,sum(case when item_type ilike '%cleaning%' then charge_local else 0 end) as cleaning_local
FROM {{ref('fact_revenue')}}
GROUP BY 1,2
)

SELECT
base.*
,revenue.total_local
,revenue.taxes_local
,revenue.cleaning_local
FROM base
LEFT JOIN revenue ON base.inquiry_id = revenue.inquiry_id and base.table_source = revenue.table_source


