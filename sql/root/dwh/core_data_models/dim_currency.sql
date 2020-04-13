{{
    config(
        materialized='incremental',
    )
}}

SELECT 
dt as date
,target as currency_code
,rate as us_exchange_rate
,AVG(rate) OVER (partition by target ORDER BY dt ASC ROWS 29 PRECEDING) as rolling_average_rate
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
,1 as rolling_average_rate
FROM {{source('utils', 'currency_exchange')}}
WHERE base = 'USD'


{% if is_incremental() %}
  and dt > (select max(date) from {{ this }}) 
{% endif %}