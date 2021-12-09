{{
    config(
        materialized="table"
    )
}}

WITH building_status_calculation AS (
  SELECT DISTINCT
    forecast_versions
    , combined_building
    , unit_status
    , COUNT(*) OVER
    (PARTITION BY combined_building, unit_status, forecast_versions ) AS number_of_units_by_status_in_building
    , COUNT(*) OVER
    (PARTITION BY combined_building, forecast_versions ) AS total_number_of_units_in_building
    , CASE WHEN number_of_units_by_status_in_building = total_number_of_units_in_building THEN unit_status
           WHEN number_of_units_by_status_in_building < total_number_of_units_in_building THEN 'Live'                  
    END AS complete_building_status
  FROM
    {{ ref('unit_forecasting_unit_forecast') }}

)

, building_status AS (
SELECT
    forecast_versions
    , combined_building
    , MAX(complete_building_status) AS building_status
  FROM building_status_calculation
  GROUP BY forecast_versions, combined_building
)

SELECT
uf.forecast_versions
, uf.combined_building
, uf.city
, uf.hotel_mf
, uf.month
, bs.building_status
, SUM(uf.bookable_nights) AS bookable_nights
, SUM(uf.occupied_nights) AS occupied_nights
, SUM(uf.checkouts) AS checkouts
, SUM(uf.live_in_month) AS live_in_month
, SUM(uf.signed_in_month) AS signed_in_month
, SUM(uf.ending_live) AS ending_live
, SUM(uf.units_signed) AS units_signed
, SUM(uf.total_signed_live) AS total_signed_live
, SUM(uf.takeovers_in_month) AS takeovers_in_month
, SUM(uf.takeovers) AS takeovers
, SUM(uf.dropped_in_month) AS dropped_in_month
, SUM(uf.unit_refresh) AS unit_refresh
, SUM(uf.burn_days) AS burn_days
, SUM(uf.room_revenue) AS room_revenue
, SUM(uf.net_revenue) AS net_revenue
, SUM(uf.landlord_payments) AS landlord_payments
, SUM(uf.partnership_payments) AS partnership_payments
, SUM(uf.credit_card_fees) AS credit_card_fees
, SUM(uf.channel_fees) AS channel_fees
FROM {{ ref('unit_forecasting_unit_forecast') }} AS uf
LEFT JOIN building_status AS bs ON bs.combined_building = uf.combined_building AND bs.forecast_versions = uf.forecast_versions
GROUP BY uf.forecast_versions
  , uf.combined_building
  , uf.city
  , uf.hotel_mf
  , uf.month
  , bs.building_status