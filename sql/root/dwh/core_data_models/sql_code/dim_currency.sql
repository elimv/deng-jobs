{{
    config(
        materialized='incremental',
    )
}}

SELECT 
date
,target as currency_code
,rate as us_exchange_rate
FROM flatbook.currency_exchange_rates
WHERE base = 'USD'

{% if is_incremental() %}
  and date > (select max(date) from {{ this }}) 
{% endif %}