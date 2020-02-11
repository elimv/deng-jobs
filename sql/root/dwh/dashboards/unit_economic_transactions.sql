{{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}  

  SELECT DISTINCT
  ue_trx.*
  , round(ue_trx.amount_native*COALESCE(fx.us_exchange_rate,1),4)::real as amount_usd
  FROM {{ ref('unit_economic_transactions_stage') }} ue_trx
  LEFT JOIN dwh.core_data_models.dim_currency fx on
    fx.currency_code = ue_trx.currency and to_date(ue_trx.date) = to_date(fx.date)
    where ue_trx.date <= current_date

     {% if is_incremental() %}
  AND updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }} ) 
{% endif %}

union all

  SELECT DISTINCT
  ue_trx.*
  , round(ue_trx.amount_native*COALESCE(fx.us_exchange_rate,1),4)::real as amount_usd
  FROM {{ ref('unit_economic_transactions_stage') }} ue_trx
  LEFT JOIN dwh.core_data_models.dim_currency fx on
    fx.currency_code = ue_trx.currency and fx.date = (select max(date) from dwh.core_data_models.dim_currency)
     where ue_trx.date > current_date

     {% if is_incremental() %}
  AND updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }} ) 
{% endif %}