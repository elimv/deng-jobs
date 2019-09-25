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
  and dt > (select dateadd(day, -3, max(date)) from {{ this }}) 
{% endif %}