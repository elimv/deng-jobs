
{{
    config(
        materialized='incremental'
    )
}}


WITH  min_signed as
  (SELECT unit_id , min(sign_date) AS min_sign_date
   FROM prod_repl.flatbook_public.contracts
   GROUP BY 1)

SELECT 
       u.id,
       u.created_at::timestamp_ntz as created_at,
       u.updated_at::timestamp_ntz as updated_at,
       u.internal_ref,
       u.latitude,
       u.longitude,
       u.building_id,
       b.name as building_name,
       b.street_address,
       b.postal_code,
       COALESCE(u.city_id, b.city_id) as city_id,
       c.name as city_name,
       coalesce(b.country, u.country) as country_name,
       coalesce(b.country_code, u.country_code) as country_code,
       coalesce(b.timezone, u.timezone) as timezone,
       u.brand_id,
       u.property_type,
       u.br_count as bedroom_count,
       u.sleeps as max_occupancy,
       u.life_status,
       TO_DATE(u.availability_start_dt::timestamp_ntz) as availability_start_date, 
       TO_DATE(u.availability_end_dt::timestamp_ntz) as availability_end_date,
       TO_DATE(u.bookable_at::timestamp_ntz )as bookable_at,
       TO_DATE(u.final_guest_ready_dt::timestamp_ntz) as final_guest_ready_date,
       ms.min_sign_date as min_sign_date,
       current_timestamp::timestamp_ntz as bi_updated_at,
       current_date as partition,
       CASE 
         WHEN uf.id is null then 'NO'
         ELSE 'YES' 
      END as current_row
FROM {{source('flatbook', 'units')}} u
LEFT JOIN {{source('flatbook_public', 'buildings')}} b on u.building_id = b.id
LEFT JOIN {{source('flatbook', 'cities')}} c on u.city_id = c.id
LEFT JOIN min_signed ms ON ms.unit_id = u.id
LEFT JOIN {{this}} uf on u.id = uf.id 

{% if is_incremental() %}
  WHERE u.updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }})
{% endif %}




