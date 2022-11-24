{{
    config(
        materialized="table"
    )
}}

-- 'Naive Forecast Month'
-- ,'OR% Naive Forecast'
-- ,'OR% Overrides'
-- ,'RevPAR Naive Forecast'
-- ,'RevPAR Overrides'
-- ,'LOS Naive Forecast'
-- ,'LOS Overrides'

WITH source_table AS (
  SELECT   src.line_item
         , src.snapshot_version
         , src.building
         , src.period
         , src.value AS metric_value
  FROM {{ source ( 'anaplan','sonder_prod_1_unit_forecasting_1_1_snowflake_export_building_overrides_naive_fcst_snap')}} AS src
  WHERE src.line_item IN (
          'Naive Forecast Month'
          ,'OR% Naive Forecast'
          ,'OR% Overrides'
          ,'RevPAR Naive Forecast'
          ,'RevPAR Overrides'
          ,'LOS Naive Forecast'
          ,'LOS Overrides'
    )
    AND src.period NOT ilike 'fy%'
    AND src.period NOT ilike 'all%'
)

, pivot_metrics AS (
  SELECT *
  FROM source_table AS src
  PIVOT
  (
    MAX(src.metric_value)
    FOR src.line_item IN (
          'Naive Forecast Month'
          ,'OR% Naive Forecast'
          ,'OR% Overrides'
          ,'RevPAR Naive Forecast'
          ,'RevPAR Overrides'
          ,'LOS Naive Forecast'
          ,'LOS Overrides'
    )
  ) AS pvt (
      snapshot_version
    , building
    , period
    , naive_forecast_month
    , or_naitve_forecast
    , or_overrides
    , revpar_naive_forecast
    , revpar_overrides
    , los_naive_forecast
    , los_overrides
  )
  ORDER BY snapshot_version, building, period
)


  SELECT
      m.snapshot_version as forecast_versions
    , m.building
    , TO_DATE(m.period, 'YYYY-MM') AS month
    , m.naive_forecast_month::float as naive_forecast_month
    , m.or_naitve_forecast::float as or_naitve_forecast
    , m.or_overrides::float as or_overrides
    , m.revpar_naive_forecast::float as revpar_naive_forecast
    , m.revpar_overrides::float as revpar_overrides
    , m.los_naive_forecast::float as los_naive_forecast
    , m.los_overrides::float as los_overrides
  FROM pivot_metrics AS m
  ORDER BY m.snapshot_version, m.building, m.period
