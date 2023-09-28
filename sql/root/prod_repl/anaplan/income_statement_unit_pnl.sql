{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT pnl.line_item
         , pnl.combined_versions
         , pnl.l5_unit
         , pnl.l5_unit_code
         , pnl.period
         , pnl.value AS metric_value
  FROM {{ ref ( 'incr_income_statement_unit_pnl')}} AS pnl
  WHERE pnl.line_item IN (
      'Signed Units in Month'
      , 'Signed Units'
      , 'Ending Live Units in Month'
      , 'Takeovers in Month'
      , 'Takeovers'
      , 'Ending Live'
      , 'Total Portfolio'
      , 'Bookable Nights'
      , 'Occupied Nights'
      , 'Length of Stay (LOS)'
      , 'Occupancy rate (%)'
      , 'ADR'
      , 'RevPAR'
      , 'RentPAR'
      , 'Checkouts'
      , 'Cleaning - COGS'
      , 'Other - COGS'
      , 'Partnership  Payout'
      , 'Channel Fees'
      , 'Payment Provider Fees'
      , 'HA'
      , 'FOH'
      , 'HA & FOH Cost'
      , 'GGS Cost'
      , 'Guest Satisfaction'
      , 'Cleaning - OPEX'
      , 'Laundry'
      , 'Consumables'
      , 'Security Expenses'
      , 'Unit Driven Maintenance'
      , 'Checkout Driven R&M'
      , 'Energy'
      , 'Telecom'
      , 'Water/Sewage'
      , 'Insurance'
      , 'GAAP Rent'
      , 'Revenue'
      , 'Cost of Revenue'
      , 'Rent'
      , 'Partnership Payments'
      , 'Cleaning'
      , 'Other'
      , 'Rent Margin'
      , 'Rent Margin %'
      , 'Property Level Costs'
      , 'Customer Service'
      , 'Turnover'
      , 'Property Maintenance'
      , 'Utilities & Insurance'
      , 'Replacement Items'
      , 'Other Direct Costs'
      , 'Property Level Profit'
      , 'PLP Margin %'
      , 'Other Operating Expenses'
      , 'Research & Development'
      , 'General & Administrative'
      , 'Sales & Marketing'
      , 'Operations'
      , 'Uncategorized Expenses'
      , 'Pre-Opening Costs (POC)'
      , 'Adj. EBITDA'
      , 'Adj. EBITDA margin %'
      , 'Adj. EBITDA ex-POC'
      , 'Depreciation and Other Expenses'
      , 'Net Income'
      , 'NI margin %'
      , 'Landlord Payments'
      , 'FF&E Allowance'
      , 'Refresh'
      , 'Cash Rent'
    )
    AND pnl.period NOT ilike 'fy%'
    AND pnl.period NOT ilike 'all%'
)

, pivot_metrics AS (
  SELECT *
  FROM source_table AS src
  PIVOT
  (
    MAX(src.metric_value)
    FOR src.line_item IN (
      'Signed Units in Month'
      , 'Signed Units'
      , 'Ending Live Units in Month'
      , 'Takeovers in Month'
      , 'Takeovers'
      , 'Ending Live'
      , 'Total Portfolio'
      , 'Bookable Nights'
      , 'Occupied Nights'
      , 'Length of Stay (LOS)'
      , 'Occupancy rate (%)'
      , 'ADR'
      , 'RevPAR'
      , 'RentPAR'
      , 'Checkouts'
      , 'Cleaning - COGS'
      , 'Other - COGS'
      , 'Partnership  Payout'
      , 'Channel Fees'
      , 'Payment Provider Fees'
      , 'HA'
      , 'FOH'
      , 'HA & FOH Cost'
      , 'GGS Cost'
      , 'Guest Satisfaction'
      , 'Cleaning - OPEX'
      , 'Laundry'
      , 'Consumables'
      , 'Security Expenses'
      , 'Unit Driven Maintenance'
      , 'Checkout Driven R&M'
      , 'Energy'
      , 'Telecom'
      , 'Water/Sewage'
      , 'Insurance'
      , 'GAAP Rent'
      , 'Revenue'
      , 'Cost of Revenue'
      , 'Rent'
      , 'Partnership Payments'
      , 'Cleaning'
      , 'Other'
      , 'Rent Margin'
      , 'Rent Margin %'
      , 'Property Level Costs'
      , 'Customer Service'
      , 'Turnover'
      , 'Property Maintenance'
      , 'Utilities & Insurance'
      , 'Replacement Items'
      , 'Other Direct Costs'
      , 'Property Level Profit'
      , 'PLP Margin %'
      , 'Other Operating Expenses'
      , 'Research & Development'
      , 'General & Administrative'
      , 'Sales & Marketing'
      , 'Operations'
      , 'Uncategorized Expenses'
      , 'Pre-Opening Costs (POC)'
      , 'Adj. EBITDA'
      , 'Adj. EBITDA margin %'
      , 'Adj. EBITDA ex-POC'
      , 'Depreciation and Other Expenses'
      , 'Net Income'
      , 'NI margin %'
      , 'Landlord Payments'
      , 'FF&E Allowance'
      , 'Refresh'
      , 'Cash Rent'
    )
  ) AS pvt (
    combined_versions
    , unit
    , unit_id
    , period
    , signed_units_in_month
    , signed_units
    , ending_live_units_in_month
    , takeovers_in_month
    , takeovers
    , ending_live
    , total_portfolio
    , bookable_nights
    , occupied_nights
    , length_of_stay
    , occupancy_rate
    , ADR
    , RevPAR
    , RentPAR
    , checkouts
    , cleaning_COGS
    , other_COGS
    , partnership_payout
    , channel_fees
    , payment_provider_fees
    , HA
    , FOH
    , HA_FOH_cost
    , GGS_cost
    , guest_satisfaction
    , cleaning_OPEX
    , laundry
    , consumables
    , security_expenses
    , unit_driven_maintenance
    , checkout_driven_RM
    , energy
    , telecom
    , water_sewage
    , insurance
    , GAAP_rent
    , revenue
    , cost_of_revenue
    , rent
    , partnership_payments
    , cleaning
    , other
    , rent_margin
    , rent_margin_percent
    , property_level_costs
    , customer_service
    , turnover
    , property_maintenance
    , utilities_insurance
    , replacement_items
    , other_direct_costs
    , property_level_profit
    , PLP_margin
    , other_operating_expenses
    , research_and_development
    , general_and_administrative
    , sales_and_marketing
    , operations
    , uncategorized_expenses
    , pre_opening_costs
    , adjusted_EBITDA
    , adjusted_EBITDA_margin
    , adjusted_EBITDA_exPOC
    , depreciation_and_other_expenses
    , net_income
    , net_income_margin
    , landlord_payments
    , ffe_allowance
    , refresh
    , cash_rent
  )
  ORDER BY 1, 2, 3 --versions, unit, period
)

, pivot_building AS (
  SELECT *
  FROM (
    SELECT pnl.line_item
           , pnl.l5_unit
           , pnl.l5_unit_code
           , pnl.value AS metric_value
    FROM {{ ref ( 'incr_income_statement_unit_pnl')}} AS pnl
    WHERE pnl.line_item IN ('Building', 'City', 'Deal ID')
  )
  PIVOT(
    MAX(metric_value)
    FOR line_item IN ('Building', 'City', 'Deal ID')
  ) AS pvt_building (unit, unit_id, building, city, deal_id)
)

, pivot_actual_projection AS (
  SELECT *
  FROM (
    SELECT pnl.line_item
           , pnl.combined_versions
           , pnl.period
           , pnl.value AS metric_value
    FROM {{ ref ( 'incr_income_statement_unit_pnl')}} AS pnl
    WHERE pnl.line_item IN ('Actual/Projection')
  )
  PIVOT(
    MAX(metric_value)
    FOR line_item IN ('Actual/Projection')
  ) AS pvt_building (combined_versions, month_period, actual_projection)
)

, is_forecast_versions AS (
  SELECT fc.versions
        ,fc.unit_forecasting_key AS revenue_version
        ,fc.Type
        ,fc.Created_Date
  FROM {{ref('is_forecast_versions')}} as fc
)

  SELECT
    m.combined_versions as forecast_versions -- in group by clause
    , ver.Type as version_type
    , ver.Created_Date as version_date
    , m.unit -- in group by clause
    , b.building
    , b.city
    , m.unit_id
    , b.deal_id -- in group by clause
    , forecast.unit_status
    , forecast.hotel_mf
    , a.actual_projection
    , TO_DATE(m.period, 'YYYY-MM') AS month
    , m.ending_live_units_in_month::float AS ending_live_units_in_month
    , m.signed_units_in_month::float AS signed_units_in_month
    , m.signed_units::float AS signed_units
    , m.takeovers_in_month::float AS takeovers_in_month
    , m.takeovers::float AS takeovers
    , m.ending_live::float AS ending_live
    , m.total_portfolio::float AS total_portfolio
    , m.bookable_nights::float AS bookable_nights
    , m.occupied_nights::float AS occupied_nights
    , m.length_of_stay::float AS length_of_stay
    , (DIV0(m.occupied_nights::int,m.bookable_nights::int))::float AS occupancy_rate
    , (DIV0(m.revenue::float,m.occupied_nights::int))::float AS adr
    , (DIV0(m.revenue::float,m.bookable_nights::int))::float AS revpar
    , (DIV0(m.rent::float,m.bookable_nights::int))::float AS rentpar
    , m.checkouts::float AS checkouts
    , m.cleaning_COGS::float AS cleaning_COGS
    , m.other_COGS::float AS other_COGS
    , m.partnership_payout::float AS partnership_payout
    , m.channel_fees::float AS channel_fees
    , m.payment_provider_fees::float AS payment_provider_fees
    , m.HA::float AS HA
    , m.FOH::float AS FOH
    , m.HA_FOH_cost::float AS HA_FOH_cost
    , m.GGS_cost::float AS GGS_cost
    , m.guest_satisfaction::float AS guest_satisfaction
    , m.cleaning_OPEX::float AS cleaning_OPEX
    , m.laundry::float AS laundry
    , m.consumables::float AS consumables
    , m.security_expenses::float AS security_expenses
    , m.unit_driven_maintenance::float AS unit_driven_maintenance
    , m.checkout_driven_RM::float AS checkout_driven_RM
    , m.energy::float AS energy
    , m.telecom::float AS telecom
    , m.water_sewage::float AS water_sewage
    , m.insurance::float AS insurance
    , m.GAAP_rent::float AS GAAP_rent
    , m.revenue::float AS revenue
    , m.cost_of_revenue::float AS cost_of_revenue
    , m.rent::float AS rent
    , m.partnership_payments::float AS partnership_payments
    , m.cleaning::float AS cleaning
    , m.other::float AS other
    , m.rent_margin::float AS rent_margin
    , (DIV0(m.rent_margin::float,m.revenue::float))::float AS rent_margin_percent
    , m.property_level_costs::float AS property_level_costs
    , m.customer_service::float AS customer_service
    , m.turnover::float AS turnover
    , m.property_maintenance::float AS property_maintenance
    , m.utilities_insurance::float AS utilities_insurance
    , m.replacement_items::float AS replacement_items
    , m.other_direct_costs::float AS other_direct_costs
    , m.property_level_profit::float AS property_level_profit
    , (DIV0(m.property_level_profit::float,m.revenue::float))::float AS PLP_margin
    , m.other_operating_expenses::float AS other_operating_expenses
    , m.research_and_development::float AS research_and_development
    , m.general_and_administrative::float AS general_and_administrative
    , m.sales_and_marketing::float AS sales_and_marketing
    , m.operations::float AS operations
    , m.uncategorized_expenses::float AS uncategorized_expenses
    , m.pre_opening_costs::float AS pre_opening_costs
    , m.adjusted_EBITDA::float AS adjusted_EBITDA
    , (DIV0(m.adjusted_EBITDA::float,m.revenue::float))::float AS adjusted_EBITDA_margin
    , m.adjusted_EBITDA_exPOC::float AS adjusted_EBITDA_exPOC
    , m.depreciation_and_other_expenses::float AS depreciation_and_other_expenses
    , m.net_income::float AS net_income
    , (DIV0(m.net_income::float,m.revenue::float))::float AS net_income_margin
    , m.landlord_payments::float AS landlord_payments
    , m.ffe_allowance::float AS ffe_allowance
    , m.refresh::float AS refresh
    , m.cash_rent::float AS cash_rent
  FROM pivot_metrics AS m
  LEFT JOIN pivot_building AS b ON b.unit_id = m.unit_id
  LEFT JOIN
    pivot_actual_projection AS a ON
      a.combined_versions = m.combined_versions AND a.month_period = m.period
  LEFT JOIN is_forecast_versions ver on ver.versions = m.combined_versions 
  LEFT JOIN {{ref('unit_forecasting_unit_forecast')}} forecast on forecast.forecast_versions = ver.revenue_version 
  AND forecast.combined_unit = m.unit and m.unit_id = forecast.combined_unit_code AND forecast.month = TO_DATE(m.period, 'YYYY-MM')
  WHERE b.building IS NOT NULL AND b.city IS NOT NULL
  ORDER BY m.combined_versions, m.unit, b.deal_id
