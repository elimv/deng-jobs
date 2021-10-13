{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT um.line_item
         , um.combined_versions
    , um.unit
  , um.value AS metric_value
  FROM {{source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_units_master')}} AS um
  WHERE
    um.line_item IN (
      'UNIT_ID'
      , 'LEAD_ID'
      , 'BUILDINGREF'
      , 'Hotel/MF'
      , 'BEDROOMCOUNT'
      , 'Geo'
      , 'Region'
      , 'CITY'
      , 'Bookable Status'
      , 'SIGN_DATE'
      , 'TAKEOVER_DATE_CUF'
      , 'Live_Date_CUF'
      , 'DEAD_DATE'
      , 'RED_PREDICTED_TAKEOVER'
      , 'RED_PREDICTED_LIVE'
      , 'FPA_PREDICTED_LIVE'
      , 'FP&A LCD Override'
      , 'FP&A Live Override'
      , 'FP&A Drop Override'
      , 'SST Offboarding Date'
      , 'Final Sign Date'
      , 'Final Takeover Date'
      , 'Final Bookable Date'
      , 'Final Drop Date'
      , 'Burn Days Final'
    )
)

, pivot_dates AS (
  SELECT *
  FROM source_table AS src
  PIVOT
  (
    MAX(src.metric_value)
    FOR src.line_item IN (
      'UNIT_ID'
      , 'LEAD_ID'
      , 'BUILDINGREF'
      , 'Hotel/MF'
      , 'BEDROOMCOUNT'
      , 'Geo'
      , 'Region'
      , 'CITY'
      , 'Bookable Status'
      , 'SIGN_DATE'
      , 'TAKEOVER_DATE_CUF'
      , 'Live_Date_CUF'
      , 'DEAD_DATE'
      , 'RED_PREDICTED_TAKEOVER'
      , 'RED_PREDICTED_LIVE'
      , 'FPA_PREDICTED_LIVE'
      , 'FP&A LCD Override'
      , 'FP&A Live Override'
      , 'FP&A Drop Override'
      , 'SST Offboarding Date'
      , 'Final Sign Date'
      , 'Final Takeover Date'
      , 'Final Bookable Date'
      , 'Final Drop Date'
      , 'Burn Days Final'
    )
  ) AS pvt (
    forecast_versions
    , internal_ref
    , unit_id
    , lead_id
    , building_ref
    , hotel_mf
    , bedroom_count
    , geo
    , region
    , city
    , bookable_status
    , sign_date_CUF
    , takeover_CUF
    , live_date_CUF
    , dead_date_CUF
    , RED_takeover
    , RED_live
    , FPA_live
    , FPA_LCD_override
    , FPA_Live_override
    , FPA_Drop_override
    , SST_Offboarding
    , final_sign_date
    , final_takeover_date
    , final_live_date
    , final_drop_date
    , burn_days
  )
  ORDER BY 1, 3
)

SELECT *
FROM pivot_dates AS pd
WHERE pd.unit_id IS NOT NULL
  AND pd.unit_id NOT LIKE '%DUMMY%'
ORDER BY 1, 2
