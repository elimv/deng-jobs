{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT pnl.line_item
         , pnl.combined_versions
         , pnl.l_5_unit
         , pnl.period
         , pnl.value AS metric_value
  FROM {{source('anaplan', 'sonder_finance_income_statement_1_1_snowflake_export_unit_p_l')}} AS pnl
  WHERE pnl.line_item IN (
      'Signed in Month'
      , 'Takeovers in Month'
      , 'Takeovers'
      , 'Ending Live'
      , 'Total Signed & Live'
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
      , 'Credit Card Fees'
      , 'HA'
      , 'FOH'
      , 'HA Cost'
      , 'CGS Cost'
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
      , 'Landlord Payments'
      , 'Partnership Payments'
      , 'Cleaning'
      , 'Credit Card  Fees'
      , 'Other'
      , 'Adjusted Gross Profit'
      , 'Adj. Gross Margin %'
      , 'Property Level Costs'
      , 'Channel  Fees'
      , 'Customer Service'
      , 'Turnover'
      , 'Property Maintenance'
      , 'Utilities & Insurance'
      , 'Property Level Profit'
      , 'PLP Margin %'
      , 'Other Operating Expenses'
      , 'Operations'
      , 'Pre-Opening Costs (POC)'
      , 'Adj. EBITDA'
      , 'Adj. EBITDA margin %'
      , 'Adj. EBITDA ex-POC'
      , 'Depreciation and Other Expenses'
      , 'Net Income'
      , 'NI margin %'
    )
    AND pnl.period NOT LIKE 'FY%'
    AND pnl.period NOT LIKE 'All%'
)

, pivot_metrics AS (
  SELECT *
  FROM source_table AS src
  PIVOT
  (
    MAX(src.metric_value)
    FOR src.line_item IN (
      'Signed in Month'
      , 'Takeovers in Month'
      , 'Takeovers'
      , 'Ending Live'
      , 'Total Signed & Live'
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
      , 'Credit Card Fees'
      , 'HA'
      , 'FOH'
      , 'HA Cost'
      , 'CGS Cost'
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
      , 'Landlord Payments'
      , 'Partnership Payments'
      , 'Cleaning'
      , 'Credit Card  Fees'
      , 'Other'
      , 'Adjusted Gross Profit'
      , 'Adj. Gross Margin %'
      , 'Property Level Costs'
      , 'Channel  Fees'
      , 'Customer Service'
      , 'Turnover'
      , 'Property Maintenance'
      , 'Utilities & Insurance'
      , 'Property Level Profit'
      , 'PLP Margin %'
      , 'Other Operating Expenses'
      , 'Operations'
      , 'Pre-Opening Costs (POC)'
      , 'Adj. EBITDA'
      , 'Adj. EBITDA margin %'
      , 'Adj. EBITDA ex-POC'
      , 'Depreciation and Other Expenses'
      , 'Net Income'
      , 'NI margin %'
    )
  ) AS pvt (
    combined_versions
    , unit
    , period
    , signed_in_month
    , takeovers_in_month
    , takeovers
    , ending_live
    , total_signed_live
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
    , credit_card_fees
    , HA
    , FOH
    , HA_cost
    , CGS_cost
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
    , landlord_payments
    , partnership_payments
    , cleaning
    , credit_card__fees
    , other
    , adjusted_gross_profit
    , adjusted_gross_margin
    , property_level_costs
    , channel__fees
    , customer_service
    , turnover
    , property_maintenance
    , utilities_insurance
    , property_level_profit
    , PLP_margin
    , other_operating_expenses
    , operations
    , pre_opening_costs
    , adjusted_EBITDA
    , adjusted_EBITDA_margin
    , adjusted_EBITDA_exPOC
    , depreciation_and_other_expenses
    , net_income
    , net_income_margin
  )
  ORDER BY 1, 2, 3 --versions, unit, period
)

, pivot_building AS (
  SELECT *
  FROM (
    SELECT pnl.line_item
           , pnl.l_5_unit
           , pnl.value AS metric_value
    FROM {{source('anaplan', 'sonder_finance_income_statement_1_1_snowflake_export_unit_p_l')}} AS pnl
    WHERE pnl.line_item IN ('Building', 'City', 'Unit ID', 'Deal ID')
  )
  PIVOT(
    MAX(metric_value)
    FOR line_item IN ('Building', 'City', 'Unit ID', 'Deal ID')
  ) AS pvt_building (unit, building, city, unit_id, deal_id)
)

, pivot_actual_projection AS (
  SELECT *
  FROM (
    SELECT pnl.line_item
           , pnl.combined_versions
           , pnl.period
           , pnl.value AS metric_value
    FROM {{source('anaplan', 'sonder_finance_income_statement_1_1_snowflake_export_unit_p_l')}} AS pnl
    WHERE pnl.line_item IN ('Actual/Projection')
  )
  PIVOT(
    MAX(metric_value)
    FOR line_item IN ('Actual/Projection')
  ) AS pvt_building (combined_versions, month_period, actual_projection)
)

  SELECT
    m.combined_versions
    , m.unit
    , b.building
    , b.city
    , b.unit_id
    , b.deal_id
    , a.actual_projection
<<<<<<< HEAD
    , TO_DATE(m.period, 'YYYY-MM')  AS period
    , m.signed_in_month::int AS signed_in_month
    , m.takeovers_in_month::int AS takeovers_in_month
    , m.takeovers::int AS takeovers
    , m.ending_live::int AS ending_live
    , m.total_signed_live::int AS total_signed_live
    , m.bookable_nights::int AS bookable_nights
    , m.occupied_nights::int AS occupied_nights
    , m.length_of_stay::int AS length_of_stay
    , m.occupancy_rate::int AS occupancy_rate
    , m.ADR::int AS adr
    , m.RevPAR::int AS revpar
    , m.RentPAR::int AS rentpar
    , m.checkouts::int AS checkouts
    , m.cleaning_COGS::int AS cleaning_COGS
    , m.other_COGS::int AS other_COGS
    , m.partnership_payout::int AS partnership_payout
    , m.channel_fees::int AS channel_fees
    , m.credit_card_fees::int AS credit_card_fees
    , m.HA::int AS HA
    , m.FOH::int AS FOH
    , m.HA_cost::int AS HA_cost
    , m.CGS_cost::int AS CGS_cost
    , m.guest_satisfaction::int AS guest_satisfaction
    , m.cleaning_OPEX::int AS cleaning_OPEX
    , m.laundry::int AS laundry
    , m.consumables::int AS consumables
    , m.security_expenses::int AS security_expenses
    , m.unit_driven_maintenance::int AS unit_driven_maintenance
    , m.checkout_driven_RM::int AS checkout_driven_RM
    , m.energy::int AS energy
    , m.telecom::int AS telecom
    , m.water_sewage::int AS water_sewage
    , m.insurance::int AS insurance
    , m.GAAP_rent::int AS GAAP_rent
    , m.revenue::int AS revenue
    , m.cost_of_revenue::int AS cost_of_revenue
    , m.landlord_payments::int AS landlord_payments
    , m.partnership_payments::int AS partnership_payments
    , m.cleaning::int AS cleaning
    , m.other::int AS other
    , m.adjusted_gross_profit::int AS adjusted_gross_profit
    , m.adjusted_gross_margin::int AS adjusted_gross_margin
    , m.property_level_costs::int AS property_level_costs
    , m.customer_service::int AS customer_service
    , m.turnover::int AS turnover
    , m.property_maintenance::int AS property_maintenance
    , m.utilities_insurance::int AS utilities_insurance
    , m.property_level_profit::int AS property_level_profit
    , m.PLP_margin::int AS PLP_margin
    , m.other_operating_expenses::int AS other_operating_expenses
    , m.operations::int AS operations
    , m.pre_opening_costs::int AS pre_opening_costs
    , m.adjusted_EBITDA::int AS adjusted_EBITDA
    , m.adjusted_EBITDA_margin::int AS adjusted_EBITDA_margin
    , m.adjusted_EBITDA_exPOC::int AS adjusted_EBITDA_exPOC
    , m.depreciation_and_other_expenses::int AS depreciation_and_other_expenses
    , m.net_income::int AS net_income
    , m.net_income_margin::int AS net_income_margin
=======
    , m.period
    , m.signed_in_month
    , m.takeovers_in_month
    , m.takeovers
    , m.ending_live
    , m.total_signed_live
    , m.bookable_nights
    , m.occupied_nights
    , m.length_of_stay
    , m.occupancy_rate
    , m.ADR
    , m.RevPAR
    , m.RentPAR
    , m.checkouts
    , m.cleaning_COGS
    , m.other_COGS
    , m.partnership_payout
    , m.channel_fees
    , m.credit_card_fees
    , m.HA
    , m.FOH
    , m.HA_cost
    , m.CGS_cost
    , m.guest_satisfaction
    , m.cleaning_OPEX
    , m.laundry
    , m.consumables
    , m.security_expenses
    , m.unit_driven_maintenance
    , m.checkout_driven_RM
    , m.energy
    , m.telecom
    , m.water_sewage
    , m.insurance
    , m.GAAP_rent
    , m.revenue
    , m.cost_of_revenue
    , m.landlord_payments
    , m.partnership_payments
    , m.cleaning
    , m.credit_card__fees
    , m.other
    , m.adjusted_gross_profit
    , m.adjusted_gross_margin
    , m.property_level_costs
    , m.customer_service
    , m.turnover
    , m.property_maintenance
    , m.utilities_insurance
    , m.property_level_profit
    , m.PLP_margin
    , m.other_operating_expenses
    , m.operations
    , m.pre_opening_costs
    , m.adjusted_EBITDA
    , m.adjusted_EBITDA_margin
    , m.adjusted_EBITDA_exPOC
    , m.depreciation_and_other_expenses
    , m.net_income
    , m.net_income_margin
>>>>>>> ad1a2a1420434b40d432aad9da0564e3c8426255
  FROM pivot_metrics AS m
  LEFT JOIN pivot_building AS b ON b.unit = m.unit
  LEFT JOIN
    pivot_actual_projection AS a ON
      a.combined_versions = m.combined_versions AND a.month_period = m.period
  INNER JOIN {{source('core_data_models', 'dim_unit')}} AS u
  ON CAST(b.unit_id AS varchar) = CAST(u.id AS varchar)
  WHERE b.building IS NOT NULL AND b.city IS NOT NULL
  ORDER BY 1, 2, 6

