{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT forecast.line_item
         , forecast.combined_versions
    , forecast.combined_unit
  , forecast.period
  , forecast.value AS metric_value
  FROM {{source('anaplan', 'sonder_finance_unit_forecasting_1_1_unit_forecasts_export')}} AS forecast
  WHERE
    forecast.line_item IN ( 'Bookable Nights'
    , 'Occupied Nights'
    , 'Checkouts'
    , 'Live in Month'
    , 'Signed in Month'
    , 'Ending Live'
    , 'Units Signed'
    , 'Total Signed & Live'
    , 'Takeovers in Month'
    , 'Takeovers'
    , 'Dropped in Month'
    , 'Unit Refresh'
    , 'Burn Days'
    , 'Room Revenue'
    , 'Net Revenue'
    , 'Landlord Payments'
    , 'Partnership Payments'
    , 'Credit Card Fees', 'Channel Fees')
    AND forecast.period <> 'All'
)

, pivot_metrics AS (
  SELECT *
  FROM source_table AS src
  PIVOT
  (
      MAX(src.metric_value)
      FOR src.line_item IN (
        'Bookable Nights'
        , 'Occupied Nights'
        , 'Checkouts'
        , 'Live in Month'
        , 'Signed in Month'
        , 'Ending Live'
        , 'Units Signed'
        , 'Total Signed & Live'
        , 'Takeovers in Month'
        , 'Takeovers'
        , 'Dropped in Month'
        , 'Unit Refresh'
        , 'Burn Days'
        , 'Room Revenue'
        , 'Net Revenue'
        , 'Landlord Payments'
        , 'Partnership Payments'
        , 'Credit Card Fees', 'Channel Fees'
      )
  ) AS pvt (
    forecast_versions
    , combined_unit
    , period
    , bookable_nights
    , occupied_nights
    , checkouts
    , live_in_month
    , signed_in_month
    , ending_live
    , units_signed
    , total_signed_live
    , takeovers_in_month
    , takeovers
    , dropped_in_month
    , unit_refresh
    , burn_days
    , room_revenue
    , net_revenue
    , landlord_payments
    , partnership_payments
    , credit_card_fees
    , channel_fees
  )
  ORDER BY 1, 3
)

, pivot_building AS (
  SELECT *
  FROM (
      SELECT forecast.line_item
        , forecast.combined_unit
        , forecast.value AS metric_value
      FROM {{source('anaplan', 'sonder_finance_unit_forecasting_1_1_unit_forecasts_export')}} AS forecast
      WHERE forecast.line_item IN ('Combined Building', 'City', 'Hotel/MF')
    )
  PIVOT(
      MAX(metric_value)
      FOR line_item IN ('Combined Building', 'City', 'Hotel/MF')
  ) AS pvt_building (combined_unit, combined_building, city, hotel_mf)
)

, pivot_status AS (
  SELECT *
  FROM (
      SELECT forecast.line_item
        , forecast.combined_versions
        , forecast.combined_unit
        , forecast.value AS metric_value
      FROM {{source('anaplan', 'sonder_finance_unit_forecasting_1_1_unit_forecasts_export')}} AS forecast
      WHERE forecast.line_item IN ('Unit Status')
    )
  PIVOT(
      MAX(metric_value)
      FOR line_item IN ('Unit Status')
  ) AS pvt_status (forecast_versions, combined_unit, unit_status)
)

SELECT m.forecast_versions
  , m.combined_unit
  , b.combined_building
  , b.city
  , b.hotel_mf
  , s.unit_status
<<<<<<< HEAD
  , TO_DATE(m.period, 'YYYY-MM') AS period
  , m.bookable_nights::int AS bookable_nights
  , m.occupied_nights::int AS occupied_nights
  , m.checkouts::int AS checkouts
  , m.live_in_month::int AS live_in_month
  , m.signed_in_month::int AS signed_in_month
  , m.ending_live::int AS ending_live
  , m.units_signed::int AS units_signed
  , m.total_signed_live::int AS total_signed_live
  , m.takeovers_in_month::int AS takeovers_in_month
  , m.takeovers::int AS takeovers
  , m.dropped_in_month::int AS dropped_in_month
  , m.unit_refresh::int AS unit_refresh
  , m.burn_days::int AS burn_days
  , m.room_revenue::int AS room_revenue
  , m.net_revenue::int AS net_revenue
  , m.landlord_payments::int AS landlord_payments
  , m.partnership_payments::int AS partnership_payments
  , m.credit_card_fees::int AS credit_card_fees
  , m.channel_fees::int AS channel_fees
=======
  , TO_CHAR(TO_DATE(m.period, 'YYYY-MM'), 'mm/dd/yyyy') AS month
  , m.bookable_nights
  , m.occupied_nights
  , m.checkouts
  , m.live_in_month
  , m.signed_in_month
  , m.ending_live
  , m.units_signed
  , m.total_signed_live
  , m.takeovers_in_month
  , m.takeovers
  , m.dropped_in_month
  , m.unit_refresh
  , m.burn_days
  , m.room_revenue
  , m.net_revenue
  , m.landlord_payments
  , m.partnership_payments
  , m.credit_card_fees
  , m.channel_fees
>>>>>>> ad1a2a1420434b40d432aad9da0564e3c8426255
FROM pivot_metrics AS m
LEFT JOIN pivot_building AS b ON b.combined_unit = m.combined_unit
LEFT JOIN pivot_status AS s ON s.forecast_versions = m.forecast_versions
  AND s.combined_unit = m.combined_unit
ORDER BY 1, 2, 3, 5
