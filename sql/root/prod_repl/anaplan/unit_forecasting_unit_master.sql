{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT um.line_item
         , um.combined_versions
    , um.unit
    , um.unit_code
  , um.value AS metric_value
  FROM {{ ref ( 'incr_unit_forecasting_unit_master')}} AS um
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
      , 'Live_Date_CUF'
      , 'DEAD_DATE'
      , 'Milestone Tracker LCD'
      , 'Milestone Tracker Live'
      , 'FP&A LCD Override'
      , 'FP&A Live Override'
      , 'FP&A Drop Override'
      , 'SST Offboarding Date'
      , 'Final Sign Date'
      , 'Final Takeover Date'
      , 'Final Handover Date - GAAP Rent: Non-Dead'
      , 'Final Bookable Date'
      , 'Final Drop Date'
      , 'Burn Days Final'
      , 'Final Handover Date'
      , 'Final Lease Term Date'
      , 'Final Lease Term Date - LL Pmts'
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
      , 'Live_Date_CUF'
      , 'DEAD_DATE'
      , 'Milestone Tracker LCD'
      , 'Milestone Tracker Live'
      , 'FP&A LCD Override'
      , 'FP&A Live Override'
      , 'FP&A Drop Override'
      , 'SST Offboarding Date'
      , 'Final Sign Date'
      , 'Final Takeover Date'
      , 'Final Handover Date - GAAP Rent: Non-Dead'
      , 'Final Bookable Date'
      , 'Final Drop Date'
      , 'Burn Days Final'
      , 'Final Handover Date'
      , 'Final Lease Term Date'
      , 'Final Lease Term Date - LL Pmts'
    )
  ) AS pvt (
    forecast_versions
    , internal_ref
    , unit_code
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
    , live_date_CUF
    , dead_date_CUF
    , milestone_tracker_lcd
    , milestone_tracker_live
    , FPA_LCD_override
    , FPA_Live_override
    , FPA_Drop_override
    , SST_Offboarding
    , final_sign_date
    , final_takeover_date
    , final_handover_date_gaap
    , final_live_date
    , final_drop_date
    , burn_days
    , final_handover_date
    , final_lease_term_date
    , final_lease_term_date_ll_pmts
  )
  ORDER BY 1, 3
)

SELECT forecast_versions
    , internal_ref
    , unit_code
    , unit_id
    , lead_id
    , building_ref
    , hotel_mf
    , bedroom_count::int AS bedroom_count
    , geo
    , region
    , city
    , bookable_status
    , sign_date_CUF::date AS CUF_sign_date
    , live_date_CUF::date AS CUF_live_date
    , dead_date_CUF::date AS CUF_dead_date
    , milestone_tracker_lcd::date AS milestone_tracker_lcd
    , milestone_tracker_live::date AS milestone_tracker_live
    , FPA_LCD_override::date AS FPA_LCD_override_date
    , FPA_Live_override::date AS FPA_Live_override_date
    , FPA_Drop_override::date AS FPA_Drop_override_date
    , SST_Offboarding::date AS SST_Offboarding_date
    , final_sign_date::date AS final_sign_date
    , final_takeover_date::date AS final_takeover_date
    , final_handover_date_gaap::date AS final_handover_date_gaap
    , final_live_date::date AS final_live_date
    , final_drop_date::date AS final_drop_date
    , burn_days::int AS burn_days
    , final_handover_date::date AS final_handover_date
    , final_lease_term_date::date AS final_lease_term_date
    , final_lease_term_date_ll_pmts::date AS final_lease_term_date_ll_pmts
FROM pivot_dates AS pd
WHERE pd.unit_id IS NOT NULL
  AND pd.unit_id NOT ilike '%dummy%'
ORDER BY 1, 2
