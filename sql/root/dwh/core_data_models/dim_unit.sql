{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH  contract as -- This block of code finds only the most recent rent contract (lease) information to join to the units table below
  (SELECT
   unit_id ,
   sign_date,
   id as contract_id,
   operations_start_date as contract_start_date,
   end_date as contract_end_date,
   row_number() over (partition by unit_id order by updated_at desc) as update_order
   FROM {{source('flatbook', 'contracts')}}),

  dead as
  (select
    auditable_id,
    max(created_at::date) as max_created_at
    from {{ source('flatbook', 'audits') }}
    where auditable_type = 'Unit'
    and audited_changes like '%%dead%%'
    group by 1),

  onboarding as
  (select u.id,                 
    TO_DATE(min(case when upper(sih.state) = 'IDLE' then sih.created_at::timestamp_ntz else null end)) as onboarding_start_date             
    from {{source('flatbook_public', 'units')}} u  
    JOIN {{source('flatbook', 'cities')}} c on u.city_id = c.id  and c.name not ilike 'north pole'              
    JOIN {{source('panorama_public', 'spaces')}} ds on ds.flatbook_id=u.id and upper(ds.type)='UNIT'               
    JOIN {{source('panorama_public', 'pipeline_instances')}} pi ON ds.id = pi.space_id                 
    JOIN {{source('panorama_public', 'step_instances')}} si ON pi.id = si.pipeline_instance_id                 
    JOIN {{source('panorama_public', 'step_instance_histories')}} sih ON si.id = sih.step_instance_id                  
    JOIN {{source('panorama_public', 'steps')}} st ON st.id = si.step_id and upper(st.name)='TRIAGE'                 
    group by 1),  

  deal as 
  (select 
    unit_id,
    lead_id as deal_id 
    from (select unit_id,
          lead_id,
          created_at,
          updated_at,
          row_number() over (partition by unit_id order by updated_at desc) rk
          from {{source('flatbook_public', 'unit_leads')}}
        )
    where rk=1)             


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
       u.corporate_sales_booking,
       u.residence_product,
       u.hotel_product,
       TO_DATE(u.availability_start_dt::timestamp_ntz) as availability_start_date,
       TO_DATE(u.availability_end_dt::timestamp_ntz) as availability_end_date,
       u.bookable_at::timestamp_ntz as bookable_at,
       TO_DATE(u.final_guest_ready_dt::timestamp_ntz) as final_guest_ready_date,
       co.sign_date,
       co.contract_id,
       co.contract_start_date,
       co.contract_end_date,
       CASE WHEN life_status = 'dead' THEN d.max_created_at ELSE '3000-01-01' END as approx_dead_date,
       GREATEST(datediff('day',availability_start_dt,bookable_at),0) AS burn_days,
       CASE WHEN bookable_at IS NULL AND life_status <> 'dead' THEN 1
            ELSE 0 END as onboarding_unit,
       current_timestamp::timestamp_ntz as last_updated_at,
       u.created_at::timestamp_ntz as created_at,
       u.updated_at::timestamp_ntz as updated_at,
       coalesce(u.MIN_NIGHT_STAY_OVERRIDE,2) as MIN_LENGTH_OF_STAY,
       coalesce(u.MAX_NIGHT_STAY_OVERRIDE,365) as MAX_LENGTH_OF_STAY,
       onboarding_start_date,
       deal_id 
FROM {{source('flatbook_public', 'units')}} u
LEFT JOIN {{source('flatbook_public', 'buildings')}} b on u.building_id = b.id --buildings table not available in prod_repl.flatbook
LEFT JOIN {{source('flatbook', 'cities')}} c on u.city_id = c.id
LEFT JOIN {{ source('flatbook', 'neighborhoods') }} n on n.id = u.neighborhood_id
LEFT JOIN {{ source('flatbook', 'sources') }} s on u.source_id = s.id
LEFT JOIN contract co ON co.unit_id = u.id AND update_order = 1
LEFT JOIN dead d on d.auditable_id = u.id
LEFT JOIN onboarding o on o.id=u.id
LEFT JOIN deal l on l.unit_id=u.id
WHERE c.name not ilike 'north pole'







