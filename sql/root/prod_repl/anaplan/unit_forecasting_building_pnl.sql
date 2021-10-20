{{
    config(
        materialized="table"
    )
}}

  SELECT upnl.forecast_versions
    , upnl.building
    , upnl.city
    , um.geo
    , um.region
    , upnl.deal_id
    , upnl.actual_projection
    , upnl.month
    , sum(upnl.signed_in_month) AS signed_in_month
    , sum(upnl.takeovers_in_month) AS takeovers_in_month
    , sum(upnl.takeovers) AS takeovers
    , sum(upnl.ending_live) AS ending_live
    , sum(upnl.total_signed_live) AS total_signed_live
    , sum(upnl.bookable_nights) AS bookable_nights
    , sum(upnl.occupied_nights) AS occupied_nights
    , sum(upnl.length_of_stay) AS length_of_stay
    , sum(upnl.occupancy_rate) AS occupancy_rate
    , sum(upnl.ADR) AS ADR
    , sum(upnl.RevPAR) AS RevPAR
    , sum(upnl.RentPAR) AS RentPAR
    , sum(upnl.checkouts) AS checkouts
    , sum(upnl.cleaning_COGS) AS cleaning_COGS
    , sum(upnl.other_COGS) AS other_COGS
    , sum(upnl.partnership_payout) AS partnership_payout
    , sum(upnl.channel_fees) AS channel_fees
    , sum(upnl.credit_card_fees) AS credit_card_fees
    , sum(upnl.HA) AS HA
    , sum(upnl.FOH) AS FOH
    , sum(upnl.HA_cost) AS HA_cost
    , sum(upnl.CGS_cost) AS CGS_cost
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
    , sum(upnl.landlord_payments) AS landlord_payments
    , sum(upnl.partnership_payments) AS partnership_payments
    , sum(upnl.cleaning) AS cleaning
    , sum(upnl.other) AS other
    , sum(upnl.adjusted_gross_profit) AS adjusted_gross_profit
    , sum(upnl.adjusted_gross_margin) AS adjusted_gross_margin
    , sum(upnl.property_level_costs) AS property_level_costs
    , sum(upnl.customer_service) AS customer_service
    , sum(upnl.turnover) AS turnover
    , sum(upnl.property_maintenance) AS property_maintenance
    , sum(upnl.utilities_insurance) AS utilities_insurance
    , sum(upnl.property_level_profit) AS property_level_profit
    , sum(upnl.PLP_margin) AS PLP_margin
    , sum(upnl.other_operating_expenses) AS other_operating_expenses
    , sum(upnl.operations) AS operations
    , sum(upnl.pre_opening_costs) AS pre_opening_costs
    , sum(upnl.adjusted_EBITDA) AS adjusted_EBITDA
    , sum(upnl.adjusted_EBITDA_margin) AS adjusted_EBITDA_margin
    , sum(upnl.adjusted_EBITDA_exPOC) AS adjusted_EBITDA_exPOC
    , sum(upnl.depreciation_and_other_expenses) AS depreciation_and_other_expenses
    , sum(upnl.net_income) AS net_income
    , sum(upnl.net_income_margin) AS net_income_margin
    FROM {{ref('unit_forecasting_unit_pnl')}} AS upnl
    LEFT JOIN {{ref('unit_forecasting_unit_master')}} AS um ON upnl.unit_id = um.unit_id
GROUP BY upnl.forecast_versions
    , upnl.building
    , upnl.city
    , um.geo
    , um.region
    , upnl.deal_id
    , upnl.actual_projection
    , upnl.month