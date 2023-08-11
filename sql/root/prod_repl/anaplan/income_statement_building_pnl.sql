{{
    config(
        materialized="table"
    )
}}

SELECT upnl.forecast_versions
    , upnl.version_type
    , upnl.version_date
    , upnl.building
    , upnl.city
    , c.geo
    , c.region
    , max(upnl.deal_id) AS deal_id
    , forecast.building_status
    , forecast.hotel_mf
    , upnl.actual_projection
    , upnl.month
    , sum(upnl.ending_live_units_in_month) AS ending_live_units_in_month
    , sum(upnl.signed_units_in_month) AS signed_units_in_month
    , sum(upnl.signed_units) AS signed_units
    , sum(upnl.takeovers_in_month) AS takeovers_in_month
    , sum(upnl.takeovers) AS takeovers
    , sum(upnl.ending_live) AS ending_live
    , sum(upnl.total_portfolio) AS total_portfolio
    , sum(upnl.bookable_nights) AS bookable_nights
    , sum(upnl.occupied_nights) AS occupied_nights
    , DIV0(sum(upnl.occupied_nights),sum(upnl.checkouts)) AS length_of_stay
    , DIV0(sum(upnl.occupied_nights),sum(upnl.bookable_nights)) AS occupancy_rate
    , DIV0(sum(upnl.revenue),sum(upnl.occupied_nights)) AS ADR
    , DIV0(sum(upnl.revenue),sum(upnl.bookable_nights)) AS RevPAR
    , DIV0(sum(upnl.rent),sum(upnl.bookable_nights)) AS RentPAR
    , sum(upnl.checkouts) AS checkouts
    , sum(upnl.cleaning_COGS) AS cleaning_COGS
    , sum(upnl.other_COGS) AS other_COGS
    , sum(upnl.partnership_payout) AS partnership_payout
    , sum(upnl.channel_fees) AS channel_fees
    , sum(upnl.payment_provider_fees) AS payment_provider_fees
    , sum(upnl.HA) AS HA
    , sum(upnl.FOH) AS FOH
    , sum(upnl.HA_FOH_cost) AS HA_FOH_cost
    , sum(upnl.GGS_cost) AS GGS_cost
    , sum(upnl.guest_satisfaction) AS guest_satisfaction
    , sum(upnl.cleaning_OPEX) AS cleaning_OPEX
    , sum(upnl.laundry) AS laundry
    , sum(upnl.consumables) AS consumables
    , sum(upnl.security_expenses) AS security_expenses
    , sum(upnl.unit_driven_maintenance) AS unit_driven_maintenance
    , sum(upnl.checkout_driven_RM) AS checkout_driven_RM
    , sum(upnl.energy) AS energy
    , sum(upnl.telecom) AS telecom
    , sum(upnl.water_sewage) AS water_sewage
    , sum(upnl.insurance) AS insurance
    , sum(upnl.GAAP_rent) AS GAAP_rent
    , sum(upnl.revenue) AS revenue
    , sum(upnl.cost_of_revenue) AS cost_of_revenue
    , sum(upnl.rent) AS rent
    , sum(upnl.partnership_payments) AS partnership_payments
    , sum(upnl.cleaning) AS cleaning
    , sum(upnl.other) AS other
    , sum(upnl.rent_margin) AS rent_margin
    , DIV0(sum(upnl.rent_margin),sum(upnl.revenue)) AS rent_margin_percent
    , sum(upnl.property_level_costs) AS property_level_costs
    , sum(upnl.customer_service) AS customer_service
    , sum(upnl.turnover) AS turnover
    , sum(upnl.property_maintenance) AS property_maintenance
    , sum(upnl.utilities_insurance) AS utilities_insurance
    , sum(upnl.replacement_items) AS replacement_items
    , sum(upnl.other_direct_costs) AS other_direct_costs
    , sum(upnl.property_level_profit) AS property_level_profit
    , DIV0(sum(upnl.property_level_profit),sum(upnl.revenue)) AS PLP_margin
    , sum(upnl.other_operating_expenses) AS other_operating_expenses
    , sum(upnl.research_and_development) AS research_and_development
    , sum(upnl.general_and_administrative) AS general_and_administrative
    , sum(upnl.sales_and_marketing) AS sales_and_marketing
    , sum(upnl.operations) AS operations
    , sum(upnl.uncategorized_expenses) AS uncategorized_expenses
    , sum(upnl.pre_opening_costs) AS pre_opening_costs
    , sum(upnl.adjusted_EBITDA) AS adjusted_EBITDA
    , DIV0(sum(upnl.adjusted_EBITDA),sum(upnl.revenue)) AS adjusted_EBITDA_margin
    , sum(upnl.adjusted_EBITDA_exPOC) AS adjusted_EBITDA_exPOC
    , sum(upnl.depreciation_and_other_expenses) AS depreciation_and_other_expenses
    , sum(upnl.net_income) AS net_income
    , DIV0(sum(upnl.net_income),sum(upnl.revenue)) AS net_income_margin
    , sum(upnl.landlord_payments) AS landlord_payments
    , sum(upnl.ffe_allowance) AS ffe_allowance
    , sum(upnl.refresh) AS refresh
    , sum(upnl.cash_rent) AS cash_rent
    FROM {{ref('income_statement_unit_pnl')}} AS upnl
    LEFT JOIN {{ref('unit_forecasting_city_mapping')}} AS c ON  c.city = upnl.city
    LEFT JOIN {{ref('is_forecast_versions')}} AS v ON v.versions = upnl.forecast_versions -- UPDATED
    LEFT JOIN {{ref('unit_forecasting_building_forecast')}} AS forecast ON forecast.forecast_versions = v.unit_forecasting_key 
        AND forecast.combined_building = upnl.building AND forecast.month = upnl.month
GROUP BY upnl.forecast_versions
    , upnl.version_type
    , upnl.version_date
    , upnl.building
    , upnl.city
    , c.geo
    , c.region
    , forecast.building_status
    , forecast.hotel_mf
    , upnl.actual_projection
    , upnl.month
