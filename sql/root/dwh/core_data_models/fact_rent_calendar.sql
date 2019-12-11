{{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

SELECT DISTINCT
     concat(d.date,'-', u.id) as primary_key
    , d.date
    , u.id as unit_id
    , ps.monthly_amount /  DATE_PART('day',last_day(date)) as daily_rent
    , ps.updated_at
    FROM {{ref('dim_date')}} d
    JOIN {{source('flatbook','payment_structures')}} ps ON d.date BETWEEN ps.start_date AND ps.end_date
    JOIN {{ref('dim_unit_current_test')}} u on u.contract_id = ps.contract_id

{% if is_incremental() %}
WHERE
ps.updated_at > (select max(t.updated_at) from {{ this }} t) 
{% endif %}