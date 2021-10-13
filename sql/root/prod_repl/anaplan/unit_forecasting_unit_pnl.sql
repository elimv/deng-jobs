{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT pnl.line_item
         , pnl.combined_versions
         , pnl.unit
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
           , pnl.unit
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
    --, m.channel_fees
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
  FROM pivot_metrics AS m
  LEFT JOIN pivot_building AS b ON b.unit = m.unit
  LEFT JOIN
    pivot_actual_projection AS a ON
      a.combined_versions = m.combined_versions AND a.month_period = m.period
 -- INNER JOIN {{source('core_data_models', 'dim_unit')}} AS u
  --ON CAST(b.unit_id AS varchar) = CAST(u.id AS varchar)
  WHERE b.building IS NOT NULL AND b.city IS NOT NULL
  ORDER BY 1, 2, 6

