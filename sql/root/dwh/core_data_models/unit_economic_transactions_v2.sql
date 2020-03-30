  {{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

  SELECT -- Historical Data from LET
  ueh.* 

  FROM dwh.core_data_models.unit_economic_transactions_history_snapshot ueh
  JOIN {{source('flatbook','inquiries')}} i on ueh.inquiry_id = i.id 
  WHERE to_date(i.booked_at::timestamp_ntz) < '2019-11-01'

  UNION ALL

  SELECT DISTINCT -- STR Data from Revenue Refactor
      f.primary_key
    , f.date
    , f.unit_id
    , 'Revenue' as tx_type
    , f.item_type as category
    , f.item_type as subcategory
    , f.item_type as title
    , f.daily_charge_local as amount_native
    , f.currency_code as currency
    , 'Actual' as amount_type
    , f.inquiry_id as inquiry_id
    , 'booking' as inquiry_type
    , FALSE as is_lac
    , 'NA' as asset_type
    , f.updated_at
    , f.daily_charge_usd as amount_usd
  FROM fact_inquiry_bill f  

  -- LTR data from NetSuite UNION ALL 

{% if is_incremental() %}
  WHERE f.updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}
