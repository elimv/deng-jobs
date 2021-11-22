{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}

select 
    ph.person_id,
    ph.phone,
    ph.label,
    ph.primary
from {{source('pipedrive', 'person_phone')}} as ph
join {{source('pipedrive', 'person')}} as p
    on p.id = ph.person_id
    and p.active_flag = true