  {{
    config(
        materialized='incremental'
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
     ueh.primary_key
    , ueh.date::timestamp_ntz as date 
    , ueh.unit_id
    , ueh.tx_type
    , 'booking' as category
    , ueh.subcategory
    , ueh.title
    , ueh.amount_native
    , ueh.currency 
    , ueh.amount_type
    , ueh.inquiry_id
    , ueh.inquiry_type
    , ueh.is_lac
    , ueh.asset_type
    , ueh.updated_at
    , ueh.amount_usd
  ,'let' as table_source 
  ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date

  FROM dwh.core_data_models.unit_economic_transactions_history_snapshot ueh
  LEFT JOIN {{ref('fact_revenue_daily')}} fb on ueh.inquiry_id = fb.inquiry_id
  LEFT JOIN {{ref('fact_revenue')}} fl on ueh.inquiry_id = fl.inquiry_id
  WHERE fb.inquiry_id is null and fl.inquiry_id is null
  and fb.table_source='inquiries'
  and fl.table_source='lease_inquiries'
  and ueh.tx_type = 'Revenue'

  UNION ALL

  SELECT DISTINCT -- STR Data from Revenue Refactor
      f.primary_key
    , f.date::timestamp_ntz as date
    , f.unit_id
    , 'Revenue' as tx_type
    , 'booking' as category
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
    , f.table_source
      ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date
  FROM {{ref('fact_revenue_daily')}} f
  where table_source = 'inquiries'  

  -- LTR data from NetSuite 
  UNION ALL 

  SELECT DISTINCT 
      l.line_item_id as primary_key
    , l.bill_date::timestamp_ntz as date
    , l.unit_id
    , 'Revenue' as tx_type
    , 'booking' as category
    , 'corporate' as subcategory
    , 'corporate' as title
    , l.charge_local as amount_native
    , l.currency_code as currency 
    , 'Actual' as amount_type
    , l.inquiry_id
    , 'guest lease' as inquiry_type
    , FALSE as is_lac
    , 'NA' as asset_type
    , l.updated_at
    , l.charge_local * us_exchange_rate as amount_usd
    , l.table_source
      ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date
  FROM {{ref('fact_revenue')}} l 
  LEFT JOIN currency fx on to_date(l.bill_date) = fx.date and l.currency_code=fx.currency_code
  WHERE table_source = 'lease_inquiries'

{% if is_incremental() %}
  AND updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}
