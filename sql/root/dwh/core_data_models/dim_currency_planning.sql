{{
    config(
        materialized='incremental',
    )
}}

with base as (select
avg(us_exchange_rate) as us_exchange_rate
,currency_code
,year(date)+1 as year
from "DWH"."CORE_DATA_MODELS"."DIM_CURRENCY"
where year(date) <= year(current_date)-1
group by 2,3)

select 
d.date
,b.currency_code
,b.us_exchange_rate
from dwh.core_data_models.dim_date d
join base b on year(d.date)=b.year

{% if is_incremental() %}
  and date > (select max(date) from {{ this }}) 
{% endif %}