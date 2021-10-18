{{
    config(
        materialized="table"
    )
}}

SELECT
uf.forecast_versions,
uf.combined_building,
uf.city,
uf.hotel_mf,
<<<<<<< HEAD
uf.period as period,
=======
to_date(month) as month,
>>>>>>> ad1a2a1420434b40d432aad9da0564e3c8426255
SUM(uf.bookable_nights) AS bookable_nights,
SUM(uf.occupied_nights) AS occupied_nights,
SUM(uf.checkouts) AS checkouts,
SUM(uf.live_in_month) AS live_in_month,
SUM(uf.signed_in_month) AS signed_in_month,
SUM(uf.ending_live) AS ending_live,
SUM(uf.units_signed) AS units_signed,
SUM(uf.total_signed_live) AS total_signed_live,
SUM(uf.takeovers_in_month) AS takeovers_in_month,
SUM(uf.takeovers) AS takeovers,
SUM(uf.dropped_in_month) AS dropped_in_month,
SUM(uf.unit_refresh) AS unit_refresh,
SUM(uf.burn_days) AS burn_days,
SUM(uf.room_revenue) AS room_revenue,
SUM(uf.net_revenue) AS net_revenue,
SUM(uf.landlord_payments) AS landlord_payments,
SUM(uf.partnership_payments) AS partnership_payments,
SUM(uf.credit_card_fees) AS credit_card_fees,
SUM(uf.channel_fees) AS channel_fees
FROM {{ref('unit_forecasting_unit_forecast')}} AS uf
GROUP BY uf.forecast_versions,
uf.combined_building,
uf.city,
uf.hotel_mf,
<<<<<<< HEAD
uf.period
=======
to_date(month)
>>>>>>> ad1a2a1420434b40d432aad9da0564e3c8426255
