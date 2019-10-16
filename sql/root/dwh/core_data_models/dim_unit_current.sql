{{
    config(
        materialized='incremental',
        unique_key='id'
    )
}}


SELECT DISTINCT
       u.id,
       internal_ref,
       building_ref,
       source,
       source_id,
       latitude,
       longitude,
       building_id,
       building_name,
       street_address,
       postal_code,
       city_id,
       city,
       neighborhood,
       country_name,
       country_code,
       timezone,
       property_type,
       bedroom_count,
       sleeps,
       life_status,
       rental_type,
       availability_start_date, 
       availability_end_date,
       bookable_date,
       final_guest_ready_date,
       min_sign_date,
       last_updated_at,
       created_timestamp,
       max(u.updated_timestamp) as updated_timestamp,
       datestr
FROM {{ref('dim_unit')}} as u 
JOIN
(select 
  id,
  updated_timestamp,
row_number() over (partition by id order by updated_timestamp desc) as row_number
from {{ref('dim_unit')}}) as o 
    on u.id = o.id 
    and o.updated_timestamp::timestamp_ntz = u.updated_timestamp::timestamp_ntz

{% if is_incremental() %}
  WHERE u.updated_timestamp::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }})
AND o.row_number = 1
{% endif %}

GROUP BY
1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,datestr


