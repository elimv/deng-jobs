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
, uf.version_type
, uf.version_date
, uf.combined_building
, uf.deal_id
, uf.city
, uf.hotel_mf
, uf.month
, bs.building_status
, uf.actual_projection
, SUM(uf.bookable_nights) AS bookable_nights
, SUM(uf.occupied_nights) AS occupied_nights
, SUM(uf.checkouts) AS checkouts
, SUM(uf.ending_live_units_in_month) AS ending_live_units_in_month
, SUM(uf.signed_units_in_month) AS signed_units_in_month
, SUM(uf.ending_live) AS ending_live
, SUM(uf.signed_units) AS signed_units
, SUM(uf.total_portfolio) AS total_portfolio
, SUM(uf.takeovers_in_month) AS takeovers_in_month
, SUM(uf.takeovers) AS takeovers
, SUM(uf.handovers_in_month) AS handovers_in_month
, SUM(uf.handovers) AS handovers
, SUM(uf.dropped_in_month) AS dropped_in_month
, SUM(uf.dropped_units) AS dropped_units
, SUM(uf.lease_termination_active) AS lease_termination_active
, SUM(uf.lease_termination_in_month_active) AS lease_termination_in_month_active
, SUM(uf.lease_closed_snl) AS lease_closed_snl
, SUM(uf.lease_closed_in_month_snl) AS lease_closed_in_month_snl
, SUM(uf.unit_refresh) AS unit_refresh
, SUM(uf.lead_time) AS lead_time
, SUM(uf.burn_days) AS burn_days
, SUM(uf.room_revenue) AS room_revenue
, SUM(uf.revenue_provision) AS revenue_provision
, SUM(uf.cancel_revenue) AS cancel_revenue
, SUM(uf.revenue) AS revenue
, SUM(uf.gaap_rent) AS gaap_rent
, SUM(uf.ffe_financing) AS ffe_financing
, SUM(uf.landlord_payments) AS landlord_payments
, SUM(uf.landlord_payments_forecast_only) AS landlord_payments_forecast_only
, SUM(uf.partnership_payments) AS partnership_payments
, SUM(uf.payment_provider_fees) AS payment_provider_fees
, SUM(uf.channel_fees) AS channel_fees
, SUM(uf.units_in_gaap_rent) AS units_in_gaap_rent
, SUM(uf.units_in_landlord_payments) AS units_in_landlord_payments
, SUM(uf.cash_rent) AS cash_rent
, SUM(uf.cash_rent_forecast_only) AS cash_rent_forecast_only
, SUM(uf.gaap_rent_forecast_only) AS gaap_rent_forecast_only
, SUM(uf.lease_termination_active_building_level) AS lease_termination_active_building_level
, SUM(uf.lease_termination_in_month_active_building_level) AS lease_termination_in_month_active_building_level
FROM {{ ref('unit_forecasting_unit_forecast') }} AS uf
LEFT JOIN building_status AS bs ON bs.combined_building = uf.combined_building AND bs.forecast_versions = uf.forecast_versions
GROUP BY uf.forecast_versions
  , uf.version_type
  , uf.version_date
  , uf.combined_building
  , uf.deal_id
  , uf.city
  , uf.hotel_mf
  , uf.month
  , bs.building_status
  , uf.actual_projection