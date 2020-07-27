{{
    config(
        materialized='incremental',
        unique_key='primary_key',
        schema = "staging"
    )
}}

WITH max_date as (
select 
max(date) as date
,currency_code
from {{ref('dim_currency')}}
group by 2),

base as (
select 
c.date
,c.currency_code
,c.rolling_average_rate
from {{ref('dim_currency')}} c
join max_date md on c.date=md.date
)

select distinct
concat(d.date,b.currency_code) as primary_key
,d.date
,b.currency_code
,b.rolling_average_rate
from base b
join {{ref('dim_date')}} d on d.date between b.date and dateadd('year',2,current_date())

{% if is_incremental() %}
  where d.date > (select dateadd('year',-2,max(date)) from {{ this }}) 
{% endif %}