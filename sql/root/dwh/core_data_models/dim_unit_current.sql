{{
    config(
        materialized='incremental',
        unique_key='id'
    )
}}


SELECT DISTINCT
       id,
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
       max(updated_timestamp) as updated_timestamp,
       datestr
FROM {{ref('dim_unit')}} 

{% if is_incremental() %}
  WHERE updated_timestamp > (select max(updated_timestamp::timestamp_ntz) from {{ this }})


GROUP BY
1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,datestr
{% endif %}

