
{{
    config(
        materialized='incremental',
        unique_key='id' 
    )
}}


SELECT 
       u.id,
       to_date(u.created_at) as created_at,
       u.updated_at::timestamp_ntz as updated_at,
       u.internal_ref as internal_ref,
       u.building_id as building_id,
       b.name as building_name,
       b.street_address,
       COALESCE(u.city_id, b.city_id) as city_id,
       u.brand_id,
       u.property_type,
       u.br_count as bedroom_count,
       u.sleeps as max_occupancy,
       TO_DATE(u.availability_start_dt::timestamp_ntz) as availability_start_date, 
       TO_DATE(u.availability_end_dt::timestamp_ntz) as availability_end_date,
       TO_DATE(u.bookable_at::timestamp_ntz )as bookable_at,
       TO_DATE(u.final_guest_ready_dt::timestamp_ntz) as final_guest_ready_date,
       --Add min sign date
       current_timestamp as bi_updated_at,
       current_date as partition
FROM prod_repl.flatbook_public.units u
LEFT JOIN prod_repl.flatbook_public.buildings b on u.building_id = b.id
WHERE  u._fivetran_deleted = FALSE 
{% if is_incremental() %}
  and u.updated_at::timestamp_ntz > (select max(updated_at) from {{ this }}) 
{% endif %}

