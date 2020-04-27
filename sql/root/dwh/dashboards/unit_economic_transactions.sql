{{
    config(
        materialized='table'
    )
}}  

  SELECT DISTINCT
  ue_trx.*
  , round(ue_trx.amount_native*COALESCE(fx.us_exchange_rate,1),4)::real as amount_usd
  FROM {{ ref('unit_economic_transactions_stage') }} ue_trx
  LEFT JOIN prod_repl.core_data_models.dim_currency fx on
    fx.currency_code = ue_trx.currency and to_date(ue_trx.date) = to_date(fx.date)
    where ue_trx.date <= current_date

union all

  SELECT DISTINCT
  ue_trx.*
  , round(ue_trx.amount_native*COALESCE(fx.us_exchange_rate,1),4)::real as amount_usd
  FROM {{ ref('unit_economic_transactions_stage') }} ue_trx
  LEFT JOIN prod_repl.core_data_models.dim_currency fx on
    fx.currency_code = ue_trx.currency and fx.date = (select max(date) from prod_repl.core_data_models.dim_currency)
     where ue_trx.date > current_date