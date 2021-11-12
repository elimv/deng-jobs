{{
    config(
        materialized="table"
    )
}}

select 
    ph.person_id,
    ph.phone,
    ph.label,
    ph.primary
from {{source('pipedrive', 'person_phone')}} as ph
join person as p
    on p.id = ph.person_id
    and p.active_flag = true