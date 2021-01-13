{{
    config(
        materialized='incremental',
        unique_key='primary_key',
        schema = "staging"
    )
}}

SELECT DISTINCT
     concat(d.date,'-', u.id) as primary_key
    , d.date
    , u.id as unit_id
    , ps.contract_id
    , CASE WHEN (month(date)=month(ps.start_date) and day(ps.start_date)<>1) THEN ps.monthly_amount /  (DATEDIFF('day',ps.start_date,last_day(date))+1)
           WHEN (month(date)=month(ps.end_date) and day(ps.end_date)<>day(last_day(ps.end_date))) THEN ps.monthly_amount /  (DATEDIFF('day',date_trunc('month',date),ps.end_date)+1)
      ELSE ps.monthly_amount /  DATE_PART('day',last_day(date)) END as daily_rent
    , max(ps.updated_at) as updated_at
    FROM {{ref('dim_date')}} d
    JOIN {{source('flatbook','payment_structures')}} ps ON d.date BETWEEN ps.start_date AND ps.end_date
    JOIN {{ref('dim_unit')}} u on u.contract_id = ps.contract_id

{% if is_incremental() %}
WHERE
ps.updated_at > (select max(t.updated_at) from {{ this }} t) 
{% endif %}

group by 1,2,3,4,5
