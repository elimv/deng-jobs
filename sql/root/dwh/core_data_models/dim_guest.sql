{{
    config(
        materialized='incremental',
        unique_key='account_id' 
    )
}}

SELECT DISTINCT
i.account_id as guest_account_id
,a.created_at
,a.updated_at
FROM flatbook.inquiries i
JOIN flatbook.accounts a on i.account_id = a.id
--LEFT JOIN flatbook.accounts_phone_numbers p on a.id = p.account_id

/*
IDEAL FUTURE STATE
guest_uuid
e-mail
account_id
first_name
last_name
current_city_id
updated_at
created_at
signup_city_id
signup_date*/

{% if is_incremental() %}
  and updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }}) 
{% endif %}