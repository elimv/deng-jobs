{{
    config(
        materialized='incremental',
    )
}}

SELECT 
dt as date
,target as currency_code
,rate as us_exchange_rate
FROM {{source('utils', 'currency_exchange')}}
WHERE base = 'USD'

{% if is_incremental() %}
  and dt > (select max(date) from {{ this }}) 
{% endif %}

UNION

SELECT 
dt as date
,'USD' as currency_code
,1 as us_exchange_rate
FROM {{source('utils', 'currency_exchange')}}
WHERE base = 'USD'


{% if is_incremental() %}
  and dt > (select max(date) from {{ this }}) 
{% endif %}