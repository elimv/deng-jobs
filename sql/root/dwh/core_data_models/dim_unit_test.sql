{{
    config(
        materialized='incremental',
    )
}}
SELECT  -- This block of code returns the final result set and filters out the row_number column used below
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
       sign_date,
       contract_id,
       contract_start_date,
       contract_end_date,
       last_updated_at,
       created_timestamp,
       updated_timestamp,
       datestr

FROM(
WITH  contract as -- This block of code finds only the most recent rent contract (lease) information to join to the units table below
  (SELECT 
   unit_id , 
   sign_date,
   id as contract_id,
   operations_start_date as contract_start_date,
   end_date as contract_end_date,
   row_number() over (partition by unit_id order by updated_at desc) as update_order
   FROM {{source('flatbook', 'contracts')}})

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
       co.sign_date,
       co.contract_id,
       co.contract_start_date,
       co.contract_end_date,
       current_timestamp::timestamp_ntz as last_updated_at,
       u.created_at::timestamp_ntz as created_timestamp,
       u.updated_at::timestamp_ntz as updated_timestamp,
       row_number() over (partition by concat(u.id,
                                              coalesce(u.internal_ref,''),
                                              coalesce(b.name,''),
                                              COALESCE(b.street_address, u.street_address),
                                              coalesce(n.name,''),
                                              coalesce(u.property_type,''),
                                              coalesce(u.life_status,''),
                                              coalesce(TO_DATE(u.availability_start_dt::timestamp_ntz), '2001-01-01'),
                                              coalesce(TO_DATE(u.availability_end_dt::timestamp_ntz),'2001-01-01'),
                                              coalesce(TO_DATE(u.bookable_at::timestamp_ntz ),'2001-01-01'),
                                              coalesce(TO_DATE(u.final_guest_ready_dt::timestamp_ntz),'2001-01-01'),
                                              coalesce(TO_DATE(co.sign_date::timestamp_ntz),'2001-01-01'),
                                              coalesce(TO_DATE(co.contract_start_date::timestamp_ntz),'2001-01-01'),
                                              coalesce(TO_DATE(co.contract_end_date::timestamp_ntz),'2001-01-01'))
        order by u.updated_at::timestamp_ntz desc) as row_number, -- Since upstream units table has hundreds of columns, sometimes multiple updated_ats appear when only one of the columns used in this table have changed.  This enables us to avoid adding duplicate rows to the table through incremental loads. 
       to_date(u.updated_at) as datestr

FROM {{source('flatbook', 'units')}} u
LEFT JOIN {{source('flatbook_public', 'buildings')}} b on u.building_id = b.id --buildings table not available in prod_repl.flatbook
LEFT JOIN {{source('flatbook', 'cities')}} c on u.city_id = c.id
LEFT JOIN {{ source('flatbook', 'neighborhoods') }} n on n.id = u.neighborhood_id
LEFT JOIN {{ source('flatbook', 'sources') }} s on u.source_id = s.id
LEFT JOIN contract co ON co.unit_id = u.id AND update_order = 1

{% if is_incremental() %}
LEFT JOIN (select * from {{this}} 
           where last_updated_at::timestamp_ntz = (select max(last_updated_at::timestamp_ntz) from {{this}})) t on u.id = t.id 
  WHERE u.updated_at::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }} ) -- ensuring that only changes since the last table refresh in the subset of attributes we're pulling flatbook.units will be added to dim_unit
  AND(
       coalesce(u.internal_ref,'') <> coalesce(t.internal_ref,'') OR
       coalesce(b.name,'') <> coalesce(t.building_name,'') OR
       COALESCE(b.street_address, u.street_address) <> coalesce(t.street_address,'') OR
       coalesce(n.name,'') <> coalesce(t.neighborhood,'') OR
       coalesce(u.property_type,'') <> coalesce(t.property_type,'') OR
       coalesce(u.life_status,'') <> coalesce(t.life_status,'') OR
       coalesce(TO_DATE(u.availability_start_dt::timestamp_ntz), '2001-01-01') <> coalesce(t.availability_start_date, '2001-01-01') OR -- adding arbitrary dates here to ensure this logic captures nulls
       coalesce(TO_DATE(u.availability_end_dt::timestamp_ntz),'2001-01-01') <> coalesce(t.availability_end_date,'2001-01-01') OR
       coalesce(TO_DATE(u.bookable_at::timestamp_ntz ),'2001-01-01')<> coalesce(t.bookable_date,'2001-01-01') OR
       coalesce(TO_DATE(u.final_guest_ready_dt::timestamp_ntz),'2001-01-01') <> coalesce(t.final_guest_ready_date,'2001-01-01') OR
       coalesce(TO_DATE(co.sign_date::timestamp_ntz),'2001-01-01') <> coalesce(TO_DATE(t.sign_date::timestamp_ntz),'2001-01-01') OR
       coalesce(TO_DATE(co.contract_start_date::timestamp_ntz),'2001-01-01') <> coalesce(TO_DATE(t.contract_start_date::timestamp_ntz),'2001-01-01') OR
       coalesce(TO_DATE(co.contract_end_date::timestamp_ntz),'2001-01-01') <> coalesce(TO_DATE(t.contract_end_date::timestamp_ntz),'2001-01-01')
     )
  {% endif %}
     ) WHERE row_number = 1





