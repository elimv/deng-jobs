{{
    config(
        materialized='table',
        unique_key='account_id' 
    )
}}

SELECT DISTINCT
i.account_id as guest_account_id
,a.created_at::timestamp_ntz as created_at
,a.updated_at::timestamp_ntz as updated_at
FROM {{source('flatbook', 'inquiries')}} i
JOIN {{source('flatbook_public', 'accounts')}} a on i.account_id = a.id

/*
{% if is_incremental() %}
  and a.updated_at::timestamp_ntz > (select dateadd(day, -3, max(updated_at)::timestamp_ntz) from {{ this }}) 
{% endif %} */