{{
    config({
    "post_hook": "grant select on {{ this }} to role READONLY_GENERAL",
    "materialized": "table",
    "tags": "anaplan_public"
  })
}}

SELECT
  n.forecast_versions,
  v.created_date::date as created_date,
  v.type,
  n.building,
  n.month,
  n.is_naive_forecast_month,
  n.or_naive_forecast,
  n.or_overrides,
  n.revpar_naive_forecast,
  n.revpar_overrides,
  n.los_naive_forecast,
  n.los_overrides
FROM {{ref('unit_forecasting_naive_forecast_input')}} n 
LEFT JOIN {{ref('uf_forecast_versions')}} v ON v.versions = n.forecast_versions
WHERE v.type IN ('Revenue Forecast','Revenue Hedged Forecast')
-- NOTE THAT FP&A'S FIRST "HEDGED" FORECAST STARTED ON SEPT 14, 2022