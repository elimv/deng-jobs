  {{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

  SELECT -- Historical Data from LET
  ueh.* 

  FROM dwh.core_data_models.unit_economic_transactions_history_snapshot ueh
  LEFT JOIN dashboards_staging.fact_inquiry_bill fb on ueh.inquiry_id = fb.inquiry_id
  WHERE fb.inquiry_id is null
  AND category <> 'guest lease' and subcategory <> 'corporate'

  UNION ALL

  SELECT DISTINCT -- STR Data from Revenue Refactor
      f.primary_key
    , f.date::timestamp_ntz
    , f.unit_id
    , 'Revenue' as tx_type
    , case when booking_modification = 'cancellation' then 'cancellation revenue'
           else f.item_type end as category
    , case when booking_modification = 'cancellation' then 'cancellation revenue'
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
  FROM dashboards_staging.fact_inquiry_bill f  

  -- LTR data from NetSuite 
  UNION ALL 

  SELECT DISTINCT -- STR Data from Revenue Refactor
      l.primary_key
    , l.bill_date::timestamp_ntz
    , l.unit_id
    , 'Revenue' as tx_type
    , 'guest lease' as category
    , 'corporate' as subcategory
    , 'corporate' as title
    , l.bill_net_amount_foreign as amount_native
    , l.currency
    , 'Actual' as amount_type
    , flex_lease_id as inquiry_id
    , 'booking' as inquiry_type
    , FALSE as is_lac
    , 'NA' as asset_type
    , l.last_modified_date::timestamp_ntz as updated_at
    , bill_amount_usd as amount_usd
  FROM dashboards_staging.fact_lease_inquiry l 

{% if is_incremental() %}
  WHERE updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}
