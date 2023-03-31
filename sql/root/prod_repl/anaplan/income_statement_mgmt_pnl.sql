{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
  SELECT pnl.line_item
         , pnl.ss_combined_versions_active_combined_versions
         , pnl.l4_cost_center
         , pnl.period
         , pnl.value AS metric_value
  FROM {{ ref( 'incr_income_statement_mgmt_pnl')}} AS pnl
  WHERE pnl.line_item IN (
       'Markets live'
      ,'Signed Units in Month'
      ,'Takeovers in Month'
      ,'Takeovers'
      ,'Ending Live'
      ,'Ending Live Units in Month'
      ,'Total Portfolio'
      ,'Bookable Nights'
      ,'Occupied Nights'
      ,'Handovers in Month'
      ,'Units in GAAP Rent'
      ,'Checkouts'
      ,'Revenue'
      ,'Cost of Revenue'
      ,'GAAP Rent'
      ,'Cleaning'
      ,'Credit Card Fees'
      ,'Partnership Payments'
      ,'Other'
      ,'Rent Margin'
      ,'Property Level Costs'
      ,'Channel Fees'
      ,'Customer Service'
      ,'HA Cost'
      ,'GGS Cost'
      ,'Guest Satisfaction'
      ,'Turnover'
      ,'Cleaning - OPEX'
      ,'Laundry'
      ,'Consumables'
      ,'Property Maintenance'
      ,'Unit Driven Maintenance'
      ,'Checkout Driven R&M'
      ,'Security Expenses'
      ,'Utilities & Insurance'
      ,'Energy'
      ,'Telecom'
      ,'Water/Sewage'
      ,'Insurance'
      ,'Replacement Items'
      ,'Other Direct Costs'
      ,'Property Level Profit'
      ,'Other Operating Expenses'
      ,'Research & Development'
      ,'General & Administrative'
      ,'Sales & Marketing'
      ,'Operations'
      ,'Uncategorized Expenses'
      ,'Refresh'
      ,'Pre-Opening Costs (POC)'
      ,'Adj. EBITDA'
      ,'Adj. EBITDA ex-POC'
      ,'Depreciation and Other Expenses'
      ,'Net Income'
      ,'HQ G&A'
      ,'City G&A'
      ,'Other G&A'
      ,'Total Other Operating Expenses'
      ,'Landlord Payments'
      ,'FF&E Allowance'
      ,'Personnel'
      ,'Overhead'
      ,'Other OpEx'
      ,'Total Other Operating Costs ex. POC'
      ,'Cash Rent'
      ,'- Performance Marketing Budget'
      ,'- Performance Marketing Forecast'
      ,'- Sales and Marketing G&A Budget'
      ,'- Sales and Marketing G&A Forecast'
      ,'Total Customer Acquisition Costs - Budget'
      ,'Total Customer Acquisition Costs - Forecast'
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
       'Markets live'
      ,'Signed Units in Month'
      ,'Takeovers in Month'
      ,'Takeovers'
      ,'Ending Live'
      ,'Ending Live Units in Month'
      ,'Total Portfolio'
      ,'Bookable Nights'
      ,'Occupied Nights'
      ,'Handovers in Month'
      ,'Units in GAAP Rent'
      ,'Checkouts'
      ,'Revenue'
      ,'Cost of Revenue'
      ,'GAAP Rent'
      ,'Cleaning'
      ,'Credit Card Fees'
      ,'Partnership Payments'
      ,'Other'
      ,'Rent Margin'
      ,'Property Level Costs'
      ,'Channel Fees'
      ,'Customer Service'
      ,'HA Cost'
      ,'GGS Cost'
      ,'Guest Satisfaction'
      ,'Turnover'
      ,'Cleaning - OPEX'
      ,'Laundry'
      ,'Consumables'
      ,'Property Maintenance'
      ,'Unit Driven Maintenance'
      ,'Checkout Driven R&M'
      ,'Security Expenses'
      ,'Utilities & Insurance'
      ,'Energy'
      ,'Telecom'
      ,'Water/Sewage'
      ,'Insurance'
      ,'Replacement Items'
      ,'Other Direct Costs'
      ,'Property Level Profit'
      ,'Other Operating Expenses'
      ,'Research & Development'
      ,'General & Administrative'
      ,'Sales & Marketing'
      ,'Operations'
      ,'Uncategorized Expenses'
      ,'Refresh'
      ,'Pre-Opening Costs (POC)'
      ,'Adj. EBITDA'
      ,'Adj. EBITDA ex-POC'
      ,'Depreciation and Other Expenses'
      ,'Net Income'
      ,'HQ G&A'
      ,'City G&A'
      ,'Other G&A'
      ,'Total Other Operating Expenses'
      ,'Landlord Payments'
      ,'FF&E Allowance'
      ,'Personnel'
      ,'Overhead'
      ,'Other OpEx'
      ,'Total Other Operating Costs ex. POC'
      ,'Cash Rent'
      ,'- Performance Marketing Budget'
      ,'- Performance Marketing Forecast'
      ,'- Sales and Marketing G&A Budget'
      ,'- Sales and Marketing G&A Forecast'
      ,'Total Customer Acquisition Costs - Budget'
      ,'Total Customer Acquisition Costs - Forecast'
    )
  ) AS pvt (
     forecast_version
    ,cost_center
    ,period
    ,markets_live
    ,signed_units_in_month
    ,takeovers_in_month
    ,takeovers
    ,ending_live
    ,ending_live_units_in_month
    ,total_portfolio
    ,bookable_nights
    ,occupied_nights
    ,handovers_in_month
    ,units_in_gaap_rent
    ,checkouts
    ,revenue
    ,cost_of_revenue
    ,gaap_rent
    ,cleaning
    ,credit_card_fees
    ,partnership_payments
    ,other
    ,rent_margin
    ,property_level_costs
    ,channel_fees
    ,customer_service
    ,ha_cost
    ,ggs_cost
    ,guest_satisfaction
    ,turnover
    ,cleaning_opex
    ,laundry
    ,consumables
    ,property_maintenance
    ,unit_driven_maintenance
    ,checkout_driven_rm
    ,security_expenses
    ,utilities_and_insurance
    ,energy
    ,telecom
    ,water_sewage
    ,insurance
    ,replacement_items
    ,other_direct_costs
    ,property_level_profit
    ,other_operating_expenses
    ,research_development
    ,general_administrative
    ,sales_marketing
    ,operations
    ,uncategorized_expenses
    ,refresh
    ,pre_opening_costs
    ,adj_ebitda
    ,adj_ebitda_expoc
    ,depreciation_and_other_expenses
    ,net_income
    ,hq_ga
    ,city_ga
    ,other_ga
    ,total_other_operating_expenses
    ,landlord_payments
    ,ffe_allowance
    ,personnel
    ,overhead
    ,other_opex
    ,total_other_operating_costs_expoc
    ,cash_rent
    ,performance_marketing_budget
    ,performance_marketing_forecast
    ,sales_and_marketing_ga_budget
    ,sales_and_marketing_ga_forecast
    ,total_customer_acq_costs_budget
    ,total_customer_acq_costs_forecast
  )
  ORDER BY 1, 2, 3 --versions, cost centre, period
)

, is_forecast_versions AS (
  SELECT fc.versions
        ,fc.Type
        ,fc.Created_Date
  FROM {{ref('is_forecast_versions')}} as fc
)

  SELECT
     a.forecast_version
    ,ver.Created_Date as Version_Date
    ,ver.Type as Version_Type
    ,a.cost_center
    ,TO_DATE(a.period, 'YYYY-MM') AS month
    ,a.markets_live::float AS markets_live
    ,a.signed_units_in_month::float AS signed_units_in_month
    ,a.takeovers_in_month::float AS takeovers_in_month
    ,a.takeovers::float AS takeovers
    ,a.ending_live::float AS ending_live
    ,a.ending_live_units_in_month::float AS ending_live_units_in_month
    ,a.total_portfolio::float AS total_portfolio
    ,a.bookable_nights::float AS bookable_nights
    ,a.occupied_nights::float AS occupied_nights
    ,a.handovers_in_month::float AS handovers_in_month
    ,a.units_in_gaap_rent::float AS units_in_gaap_rent
    ,a.checkouts::float AS checkouts
    ,(DIV0(a.occupied_nights::float,a.checkouts::float))::float AS length_of_stay
    ,(DIV0(a.occupied_nights::float,a.bookable_nights::float))::float AS occupancy_rate
    ,(DIV0(a.revenue::float,a.occupied_nights::float))::float AS ADR
    ,(DIV0(a.revenue::float,a.bookable_nights::float))::float AS REVPAR
    ,(DIV0(a.landlord_payments::float,a.bookable_nights::float))::float AS RentPAR
    ,a.revenue::float AS revenue
    ,a.cost_of_revenue::float AS cost_of_revenue
    ,a.gaap_rent::float AS gaap_rent
    ,a.cleaning::float AS cleaning
    ,a.credit_card_fees::float AS credit_card_fees
    ,a.partnership_payments::float AS partnership_payments
    ,a.other::float AS other
    ,a.rent_margin::float AS rent_margin
    ,(DIV0(a.rent_margin::float,a.revenue::float))::float AS rent_margin_perc
    ,a.property_level_costs::float AS property_level_costs
    ,a.channel_fees::float AS channel_fees
    ,a.customer_service::float AS customer_service
    ,a.ha_cost::float AS ha_cost
    ,a.ggs_cost::float AS ggs_cost
    ,a.guest_satisfaction::float AS guest_satisfaction
    ,a.turnover::float AS turnover
    ,a.cleaning_opex::float AS cleaning_opex
    ,a.laundry::float AS laundry
    ,a.consumables::float AS consumables
    ,a.property_maintenance::float AS property_maintenance
    ,a.unit_driven_maintenance::float AS unit_driven_maintenance
    ,a.checkout_driven_rm::float AS checkout_driven_rm
    ,a.security_expenses::float AS security_expenses
    ,a.utilities_and_insurance::float AS utilities_and_insurance
    ,a.energy::float AS energy
    ,a.telecom::float AS telecom
    ,a.water_sewage::float AS water_sewage
    ,a.insurance::float AS insurance
    ,a.replacement_items::float AS replacement_items
    ,a.other_direct_costs::float AS other_direct_costs
    ,a.property_level_profit::float AS property_level_profit
    ,(DIV0(a.property_level_profit::float,a.revenue::float))::float AS plp_margin_perc
    ,a.other_operating_expenses::float AS other_operating_expenses
    ,a.research_development::float AS research_development
    ,a.general_administrative::float AS general_administrative
    ,a.sales_marketing::float AS sales_marketing
    ,a.operations::float AS operations
    ,a.uncategorized_expenses::float AS uncategorized_expenses
    ,a.refresh::float AS refresh
    ,a.pre_opening_costs::float AS pre_opening_costs
    ,a.adj_ebitda::float AS adj_ebitda
    ,(DIV0(a.adj_ebitda::float,a.revenue::float))::float AS adj_ebitda_prc
    ,a.adj_ebitda_expoc::float AS adj_ebitda_expoc
    ,a.depreciation_and_other_expenses::float AS depreciation_and_other_expenses
    ,a.net_income::float AS net_income
    ,(DIV0(a.net_income::float,a.revenue::float))::float AS net_inc_perc
    ,a.hq_ga::float AS hq_ga
    ,a.city_ga::float AS city_ga
    ,a.other_ga::float AS other_ga
    ,a.total_other_operating_expenses::float AS total_other_operating_expenses
    ,a.landlord_payments::float AS landlord_payments
    ,a.ffe_allowance::float AS ffe_allowance
    ,a.personnel::float AS personnel
    ,a.overhead::float AS overhead
    ,a.other_opex::float AS other_opex
    ,a.total_other_operating_costs_expoc::float AS total_other_operating_costs_expoc
    ,a.cash_rent::float AS cash_rent
    ,a.performance_marketing_budget::float as performance_marketing_budget
    ,a.performance_marketing_forecast::float as performance_marketing_forecast
    ,a.sales_and_marketing_ga_budget::float as sales_and_marketing_ga_budget
    ,a.sales_and_marketing_ga_forecast::float as sales_and_marketing_ga_forecast
    ,a.total_customer_acq_costs_budget::float as total_customer_acq_costs_budget
    ,a.total_customer_acq_costs_forecast::float as total_customer_acq_costs_forecast
  FROM pivot_metrics AS a
  LEFT JOIN {{ref('is_forecast_versions')}} ver on ver.versions = a.forecast_version
  ORDER BY a.forecast_version, a.cost_center, TO_DATE(a.period, 'YYYY-MM')
