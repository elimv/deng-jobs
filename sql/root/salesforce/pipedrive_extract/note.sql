
{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}


select
    N.id as note_id,
    N.user_id as note_creator,
    deal_id,
    N.person_id,
    content,
    iff(pinned_to_organization_flag, org_id, null) as org_id
from {{source('pipedrive', 'note')}} as N
join {{source('pipedrive', 'deal_history')}} as DH
    on DH.id = N.deal_id
    and dh.deleted = false
    and dh._fivetran_active = true
    and dh.pipeline_id = 1
where N.active_flag = true
order by person_id
