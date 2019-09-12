

{{
    config(
        materialized='incremental',
        unique_key='id' 
    )
}}


SELECT 
       u.id 
       u.created_at::timestamp_ntz as created_at,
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
       TO_DATE(u.availability_start_dt::timestamp_ntz) as availability_start_date, #ask analytics if this needs to be a timestamp
       TO_DATE(u.availability_end_dt::timestamp_ntz) as availability_end_date,
       TO_DATE(u.bookable_at::timestamp_ntz )as bookable_at,
       TO_DATE(u.final_guest_ready_dt::timestamp_ntz) as final_guest_ready_date,
       #Need min sign date?
       currenttimestamp as bi_updated_at

FROM prod_repl.flatbook_public.units u
LEFT JOIN prod_repl.flatbook_public.buildings b on u.building_id = b.id

WHERE u.life_status <> 'dead' #Ask Analytics about this
  AND u.internal_ref NOT LIKE '[%' #Ask Analytics about this
  AND u._fivetran_deleted = FALSE #ensure that hard deletes are correct
{% if is_incremental() %}
  and u.updated_at::timestamp_ntz > (select max(updated_at) from {{ this }}) 
  #Do we want to used updated at or created at as our partition column?  
  #If something is new, is both created_at and updated_at populated?
  #We don't want to use timestamps to create partitions
  #partition column >= today-2 days to ensure we capture late arriving data
  #ephemeral table based on update or created at then left join to dim_units where row does not exist in dim_units- partial incremental dimension
#this is SCD type 2
{% endif %}