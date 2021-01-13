{{
    config(
        materialized='incremental',
        schema = "staging"
    )
}}

With raw as (
SELECT 
dt as date
,target as currency_code
,rate as us_exchange_rate
,AVG(rate) OVER (partition by target ORDER BY dt ASC ROWS 29 PRECEDING) as rolling_average_rate
FROM {{source('utils', 'currency_exchange')}}
WHERE base = 'USD'


UNION

SELECT 
dt as date
,'USD' as currency_code
,1 as us_exchange_rate
,1 as rolling_average_rate
FROM {{source('utils', 'currency_exchange')}}
WHERE base = 'USD'),

min_date as (
select 
min(date) as date
,currency_code
from raw
group by 2),

base as (
select 
c.date
,c.currency_code
,c.rolling_average_rate
from raw c
join min_date md on c.date=md.date and c.currency_code=md.currency_code
where c.currency_code not in ('USD','CAD')
)

select distinct
d.date
,b.currency_code
,b.rolling_average_rate as us_exchange_rate
,b.rolling_average_rate
from base b
join {{ref('dim_date')}} d on d.date < b.date and d.date >= dateadd('month',-19,b.date)

UNION

select
date
,currency_code
,us_exchange_rate
,rolling_average_rate
from raw


{% if is_incremental() %}
  where date > (select max(date) from {{ this }}) 
{% endif %}