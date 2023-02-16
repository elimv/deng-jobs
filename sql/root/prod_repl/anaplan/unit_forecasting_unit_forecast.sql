{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT forecast.line_item
         , forecast.combined_versions
    , forecast.combined_unit
    , forecast.combined_unit_code
  , forecast.period
  , forecast.value AS metric_value
  FROM {{ ref ( 'incr_unit_forecasting_unit_forecast')}} AS forecast
  WHERE
    forecast.line_item IN ( 'Bookable Nights'
    , 'Occupied Nights'
    , 'Checkouts'
    , 'Ending Live Units in Month'
    , 'Signed Units in Month'
    , 'Ending Live'
    , 'Signed Units'
    , 'Total Portfolio'
    , 'Takeovers in Month'
    , 'Takeovers'
    , 'Handovers in Month'
    , 'Handovers'
    , 'Dropped in Month'
    , 'Dropped Units'
    , 'Lease Termination (Active)'
    , 'Lease Termination in Month (Active)'
    , 'Lease Closed (SNL)'
    , 'Leased Closed in Month (SNL)'
    , 'Unit Refresh'
    , 'Lead Time'
    , 'Burn Days'
    , 'Room Revenue'
    , 'Revenue Provision'
    , 'Cancel Revenue'
    , 'Revenue'
    , 'GAAP Rent'
    , 'FF&E Financing'
    , 'Landlord Payments'
    , 'Landlord Payments (Forecast Only)'
    , 'Partnership Payments'
    , 'Credit Card Fees'
    , 'Channel Fees'
    , 'Units in GAAP Rent'
    , 'Units in Landlord Payments'
    , 'Cash Rent'
    , 'Cash Rent (Forecast Only)'
    , 'GAAP Rent (Forecast Only)'
    , 'Lease Termination (Active) - Building Level'
    , 'Lease Termination in Month (Active) - Building Level')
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
        , 'Ending Live Units in Month'
        , 'Signed Units in Month'
        , 'Ending Live'
        , 'Signed Units'
        , 'Total Portfolio'
        , 'Takeovers in Month'
        , 'Takeovers'
        , 'Handovers in Month'
        , 'Handovers'
        , 'Dropped in Month'
        , 'Dropped Units'
        , 'Lease Termination (Active)'
        , 'Lease Termination in Month (Active)'
        , 'Lease Closed (SNL)'
        , 'Leased Closed in Month (SNL)'
        , 'Unit Refresh'
        , 'Lead Time'
        , 'Burn Days'
        , 'Room Revenue'
        , 'Revenue Provision'
        , 'Cancel Revenue'
        , 'Revenue'
        , 'GAAP Rent'
        , 'FF&E Financing'  
        , 'Landlord Payments'
        , 'Landlord Payments (Forecast Only)'
        , 'Partnership Payments'
        , 'Credit Card Fees'
        , 'Channel Fees'
        , 'Units in GAAP Rent'
        , 'Units in Landlord Payments'
        , 'Cash Rent'
        , 'Cash Rent (Forecast Only)'
        , 'GAAP Rent (Forecast Only)'
        , 'Lease Termination (Active) - Building Level'
        , 'Lease Termination in Month (Active) - Building Level'
      )
  ) AS pvt (
    forecast_versions
    , combined_unit
    , combined_unit_code
    , period
    , bookable_nights
    , occupied_nights
    , checkouts
    , ending_live_units_in_month
    , signed_units_in_month
    , ending_live
    , signed_units
    , total_portfolio
    , takeovers_in_month
    , takeovers
    , handovers_in_month
    , handovers
    , dropped_in_month
    , dropped_units
    , lease_termination_active
    , lease_termination_in_month_active
    , lease_closed_snl
    , lease_closed_in_month_snl
    , unit_refresh
    , lead_time
    , burn_days
    , room_revenue
    , revenue_provision
    , cancel_revenue
    , revenue
    , gaap_rent
    , ffe_financing  
    , landlord_payments
    , landlord_payments_forecast_only
    , partnership_payments
    , credit_card_fees
    , channel_fees
    , units_in_gaap_rent
    , units_in_landlord_payments
    , cash_rent
    , cash_rent_forecast_only
    , gaap_rent_forecast_only 
    , lease_termination_active_building_level 
    , lease_termination_in_month_active_building_level 
  )
  ORDER BY 1, 3
)

, pivot_building AS (
  SELECT *
  FROM (
      SELECT forecast.line_item
        , forecast.combined_unit
        , forecast.combined_unit_code
        , forecast.value AS metric_value
      FROM {{ ref ( 'incr_unit_forecasting_unit_forecast')}} AS forecast
      WHERE forecast.line_item IN ('Combined Building', 'City', 'Hotel/MF')
    )
  PIVOT(
      MAX(metric_value)
      FOR line_item IN ('Combined Building', 'City', 'Hotel/MF')
  ) AS pvt_building (combined_unit, combined_unit_code, combined_building, city, hotel_mf)
)

, pivot_status AS (
  SELECT *
  FROM (
      SELECT forecast.line_item
        , forecast.combined_versions
        , forecast.combined_unit
        , forecast.combined_unit_code
        , forecast.value AS metric_value
      FROM {{ ref ( 'incr_unit_forecasting_unit_forecast')}} AS forecast
      WHERE forecast.line_item IN ('Unit Status')
    )
  PIVOT(
      MAX(metric_value)
      FOR line_item IN ('Unit Status')
  ) AS pvt_status (forecast_versions, combined_unit, combined_unit_code, unit_status)
)


, value_type AS (
  SELECT DISTINCT forecast.combined_versions
    , forecast.period
    , forecast.value AS actual_projection
  FROM {{ ref ( 'incr_unit_forecasting_unit_forecast')}} AS forecast
  WHERE forecast.line_item IN ('Actual/Projection')

)


-- ## Code block commentary:
-- Adding this piece of code to extract Deal_Id for NEW deals (Not Signed or Existing deals)
-- Deal ID format for new deals is always 'DEAL#0000Units', since thats how its maintained in Anaplan
-- Utilizing Regular-Expressions to extract Deal ID
-- Case statement ensures that we don't extract numbers that don't follow above format, since they're not New deals

, new_deal_id AS (
  SELECT DISTINCT
      forecast.line_item
    , forecast.combined_unit
    , forecast.combined_unit_code
    , REGEXP_SUBSTR(forecast.value, '\\d+') AS deal_id -- Regular expression extracts consecutive digits with length of 1 or greater
  FROM {{ ref ( 'incr_unit_forecasting_unit_forecast') }} AS forecast
  WHERE forecast.line_item IN ('Combined Unit Code')
  AND forecast.value ILIKE 'deal%'

)

-- ## Commented code block ends

, uf_forecast_versions AS (
  SELECT fc.versions
        ,fc.Type
        ,fc.Created_Date
  FROM {{ref('uf_forecast_versions')}} as fc
)

SELECT m.forecast_versions
  , ver.Type AS version_type
  , ver.Created_Date AS version_date
  , m.combined_unit
  , m.combined_unit_code
  , b.combined_building
  , id.deal_id
  , b.city
  , b.hotel_mf
  , s.unit_status
  , ap.actual_projection
  , TO_DATE(m.period, 'YYYY-MM') AS month
  , m.bookable_nights::float AS bookable_nights
  , m.occupied_nights::float AS occupied_nights
  , m.checkouts::float AS checkouts
  , m.ending_live_units_in_month::float AS ending_live_units_in_month
  , m.signed_units_in_month::float AS signed_units_in_month
  , m.ending_live::float AS ending_live
  , m.signed_units::float AS signed_units
  , m.total_portfolio::float AS total_portfolio
  , m.takeovers_in_month::float AS takeovers_in_month
  , m.takeovers::float AS takeovers
  , m.handovers_in_month::float AS handovers_in_month
  , m.handovers::float AS handovers
  , m.dropped_in_month::float AS dropped_in_month
  , m.dropped_units::float AS dropped_units
  , m.lease_termination_active::float AS lease_termination_active
  , m.lease_termination_in_month_active::float AS lease_termination_in_month_active
  , m.lease_closed_snl::float AS lease_closed_snl
  , m.lease_closed_in_month_snl::float AS lease_closed_in_month_snl
  , m.unit_refresh::float AS unit_refresh
  , m.lead_time::float AS lead_time
  , m.burn_days::float AS burn_days
  , m.room_revenue::float AS room_revenue
  , m.revenue_provision::float AS revenue_provision
  , m.cancel_revenue::float AS cancel_revenue
  , m.revenue::float AS revenue
  , m.gaap_rent::float AS gaap_rent
  , m.ffe_financing::float AS ffe_financing
  , m.landlord_payments::float AS landlord_payments
  , m.landlord_payments_forecast_only::float AS landlord_payments_forecast_only
  , m.partnership_payments::float AS partnership_payments
  , m.credit_card_fees::float AS credit_card_fees
  , m.channel_fees::float AS channel_fees
  , m.units_in_gaap_rent::float AS units_in_gaap_rent
  , m.units_in_landlord_payments::float AS units_in_landlord_payments
  , m.cash_rent::float AS cash_rent
  , m.cash_rent_forecast_only::float AS cash_rent_forecast_only
  , m.gaap_rent_forecast_only::float AS gaap_rent_forecast_only
  , m.lease_termination_active_building_level::float AS lease_termination_active_building_level
  , m.lease_termination_in_month_active_building_level::float AS lease_termination_in_month_active_building_level
FROM pivot_metrics AS m
LEFT JOIN pivot_building AS b ON b.combined_unit = m.combined_unit and b.combined_unit_code = m.combined_unit_code
LEFT JOIN uf_forecast_versions AS ver ON ver.versions = m.forecast_versions
LEFT JOIN pivot_status AS s ON s.forecast_versions = m.forecast_versions
  AND s.combined_unit = m.combined_unit AND s.combined_unit_code = m.combined_unit_code
LEFT JOIN value_type AS ap ON m.forecast_versions = ap.combined_versions
  AND m.period = ap.period
LEFT JOIN new_deal_id as id ON m.combined_unit = id.combined_unit and m.combined_unit_code = id.combined_unit_code
ORDER BY m.forecast_versions, m.combined_unit, m.combined_unit_code, b.combined_building, b.hotel_mf
