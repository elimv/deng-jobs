{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT deals.line_item
         , deals.combined_versions
    , deals.pipedrive_deal_id AS deal_name
  , deals.value AS metric_value
  FROM {{source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_pipedrive_deals')}} AS deals
  WHERE
    deals.line_item IN (
      'Deal ID'
      , 'City'
      , 'Product Type'
      , 'STATUS'
      , 'Units'
      , 'Sign Date'
      , 'LCD'
      , 'Live Date'
      , 'Signing Year'
      , 'Signing Quarter'
      , 'Burn Days'
    )
)

, pivot_dates AS (
  SELECT *
  FROM source_table AS src
  PIVOT
  (
    MAX(src.metric_value)
    FOR src.line_item IN (
      'Deal ID'
      , 'City'
      , 'Product Type'
      , 'STATUS'
      , 'Units'
      , 'Sign Date'
      , 'LCD'
      , 'Live Date'
      , 'Signing Year'
      , 'Signing Quarter'
      , 'Burn Days'
    )
  ) AS pvt (
    forecast_versions
    , deal_name
    , deal_id
    , city
    , product_type
    , deal_status
    , units
    , sign_date
    , LCD
    , live_date
    , signing_year
    , signing_quarter
    , burn_days
  )
  ORDER BY 1
)

<<<<<<< HEAD
SELECT forecast_versions
    , deal_name
    , deal_id
    , city
    , product_type
    , deal_status
    , units::int AS units
    , sign_date::date AS sign_date
    , LCD::date AS lease_commencement_date
    , live_date::date AS live_date
    , signing_year
    , signing_quarter
    , burn_days::int burn_days
=======
SELECT *
>>>>>>> ad1a2a1420434b40d432aad9da0564e3c8426255
FROM pivot_dates AS pd
WHERE
  COALESCE(
    pd.city
    , pd.product_type
    , pd.deal_status
    , pd.units
    , pd.sign_date
    , pd.LCD
    , pd.live_date
    , pd.signing_year
    , pd.signing_quarter
    , pd.burn_days
  ) IS NOT NULL
  AND pd.deal_id IS NOT NULL
ORDER BY 1
