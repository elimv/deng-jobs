  {{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

WITH currency as (
select * from {{ref('dim_currency')}}

UNION

select dcp.* from {{ref('dim_currency_planning')}} dcp
left join {{ref('dim_currency')}} dc on dcp.date=dc.date and dcp.currency_code=dc.currency_code
where dc.date is null 
)

  SELECT -- Historical Data from LET
  ueh.* 

  FROM dwh.core_data_models.unit_economic_transactions_history_snapshot ueh
  LEFT JOIN {{ref('fact_revenue_daily')}} fb on ueh.inquiry_id = fb.inquiry_id
  WHERE fb.inquiry_id is null
  AND category <> 'guest lease' and subcategory <> 'corporate'

  UNION ALL

  SELECT DISTINCT -- STR Data from Revenue Refactor
      f.primary_key
    , f.date::timestamp_ntz
    , f.unit_id
    , 'Revenue' as tx_type
    , case when booking_modification = 'cancellation' then 'short term'
           when f.item_type = 'Cleaning Fee' then 'cleaning revenue'
           else 'booking' end as category
    , case when booking_modification = 'cancellation' then 'cancellation revenue'
           when f.item_type = 'Cleaning Fee' then 'cleaning revenue'
           else f.item_type end as subcategory
    , f.item_type as title
    , f.daily_charge_local as amount_native
    , f.currency_code as currency
    , 'Actual' as amount_type
    , f.inquiry_id as inquiry_id
    , 'booking' as inquiry_type
    , FALSE as is_lac
    , 'NA' as asset_type
    , f.updated_at::timestamp_ntz
    , f.daily_charge_usd as amount_usd
  FROM {{ref('fact_revenue_daily')}} f  

  -- LTR data from NetSuite 
  UNION ALL 

  SELECT DISTINCT 
      l.line_item_id as primary_key
    , l.bill_date::timestamp_ntz
    , l.unit_id
    , 'Revenue' as tx_type
    , 'booking' as category
    , 'corporate' as subcategory
    , 'corporate' as title
    , l.charge_local as amount_native
    , l.currency_code as currency 
    , 'Actual' as amount_type
    , l.inquiry_id
    , 'booking' as inquiry_type
    , FALSE as is_lac
    , 'NA' as asset_type
    , l.updated_at
    , l.charge_local * us_exchange_rate as amount_usd
  FROM {{ref('fact_revenue')}} l 
  LEFT JOIN currency fx on to_date(l.bill_date) = fx.date and l.currency_code=fx.currency_code
  WHERE revenue_type = 'LTR'

{% if is_incremental() %}
  AND updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}
