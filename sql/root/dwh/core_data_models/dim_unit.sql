{{
    config(
        materialized='incremental',
        unique_key='id'
    )
}}


SELECT 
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
       corporate_sales_booking,
       residence_product,
       hotel_product,
       availability_start_date, 
       availability_end_date,
       bookable_date,
       final_guest_ready_date,
       sign_date,
       contract_id,
       contract_start_date,
       contract_end_date,
       approx_dead_date,
       burn_days,
       onboarding_unit,
       last_updated_at,
       created_at,
       updated_at

       FROM

       (SELECT DISTINCT
       *
       ,row_number() over (partition by id order by updated_at desc) as row_number
FROM {{ref('dim_unit_snapshots')}}) 

{% if is_incremental() %}
  WHERE row_number = 1
{% endif %}


