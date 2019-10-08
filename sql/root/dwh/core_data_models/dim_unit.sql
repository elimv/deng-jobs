{{
    config(
        materialized='incremental',
    )
}}


WITH  min_signed as
  (SELECT unit_id , min(sign_date) AS min_sign_date
   FROM prod_repl.flatbook_public.contracts
   GROUP BY 1)

SELECT 
       u.id,
       u.internal_ref,
       rtrim(REGEXP_SUBSTR(u.internal_ref, '^\\D{3,5}[[:space:]]{1}\\-[[:space:]]{1,2}(\\D{1,2}[[:space:]]{1}\\-[[:space:]]{1}){0,1}[A-Z0-9]+([[:space:]])?'), ' - ')::text as building_ref,
       s.name as source,
       u.source_id,
       COALESCE(b.latitude,u.latitude) AS latitude,
       COALESCE(b.longitude,u.longitude) AS longitude,
       u.building_id,
       b.name as building_name,
       COALESCE(b.street_address, u.street_address) AS street_address,
       COALESCE(b.postal_code, u.postal_code) AS postal_code,
       COALESCE(b.city_id, u.city_id) as city_id,
       c.name as city,
       n.name as neighborhood,
       coalesce(b.country, u.country) as country_name,
       coalesce(b.country_code, u.country_code) as country_code,
       coalesce(b.timezone, u.timezone) as timezone,
       u.property_type,
       u.br_count as bedroom_count,
       u.sleeps,
       u.life_status,
       CASE
         WHEN u.corporate_sales_booking = 'TRUE' THEN 'LTR'
         ELSE 'STR' END AS rental_type,
       TO_DATE(u.availability_start_dt::timestamp_ntz) as availability_start_date, 
       TO_DATE(u.availability_end_dt::timestamp_ntz) as availability_end_date,
       TO_DATE(u.bookable_at::timestamp_ntz )as bookable_date,
       TO_DATE(u.final_guest_ready_dt::timestamp_ntz) as final_guest_ready_date,
       ms.min_sign_date as min_sign_date,
       current_timestamp::timestamp_ntz as last_updated_at,
       u.created_at::timestamp_ntz as created_timestamp,
       u.updated_at::timestamp_ntz as updated_timestamp,
       to_date(u.updated_at) as datestr

FROM {{source('flatbook', 'units')}} u
LEFT JOIN {{source('flatbook_public', 'buildings')}} b on u.building_id = b.id --buildings table not available in prod_repl.flatbook
LEFT JOIN {{source('flatbook', 'cities')}} c on u.city_id = c.id
LEFT JOIN {{ source('flatbook', 'neighborhoods') }} n on n.id = u.neighborhood_id
LEFT JOIN {{ source('flatbook', 'sources') }} s on u.source_id = s.id
LEFT JOIN min_signed ms ON ms.unit_id = u.id
LEFT JOIN {{this}} t on u.id = t.id

{% if is_incremental() %}
  WHERE u.updated_at::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }} )
  AND(
       u.internal_ref <> t.internal_ref OR
       b.name <> t.building_name OR
       COALESCE(b.street_address, u.street_address) <> t.street_address OR
       n.name <> t.neighborhood OR
       u.property_type <> t.property_type OR
       u.life_status <> t.life_status OR
       TO_DATE(u.availability_start_dt::timestamp_ntz) <> t.availability_start_date OR
       TO_DATE(u.availability_end_dt::timestamp_ntz) <> t.availability_end_date OR
       TO_DATE(u.bookable_at::timestamp_ntz )<> t.bookable_date OR
       TO_DATE(u.final_guest_ready_dt::timestamp_ntz) <> t.final_guest_ready_date OR
       ms.min_sign_date <> t.min_sign_date
     )
{% endif %}




