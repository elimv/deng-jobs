{{
    config(
        materialized='incremental'
        ,incremental_strategy='delete+insert'
        ,unique_key='SNAPSHOT_DATE'
        ,on_schema_change='append_new_columns'
        ,post_hook= "grant select on {{ this }} to role READONLY_GENERAL"
    )
}}


SELECT
    'Pacing Projection Snapshot' as FORECAST_VERSIONS,
    CURRENT_DATE AS SNAPSHOT_DATE,
    COMBINED_BUILDING,
    BUILDING_STATUS,
    ACTUAL_PROJECTION,
    CITY,
    HOTEL_MF,
    MONTH,
    BOOKABLE_NIGHTS,
    OCCUPIED_NIGHTS,
    CHECKOUTS,
    ENDING_LIVE_UNITS_IN_MONTH,
    ENDING_LIVE,
    SIGNED_UNITS_IN_MONTH,
    SIGNED_UNITS,
    TOTAL_PORTFOLIO,
    TAKEOVERS_IN_MONTH,
    TAKEOVERS,
    HANDOVERS_IN_MONTH,
    HANDOVERS,
    DROPPED_IN_MONTH,
    DROPPED_UNITS,
    ROOM_REVENUE,
    REVENUE_PROVISION,
    CANCEL_REVENUE,
    REVENUE,
    PAYMENT_PROVIDER_FEES,
    CHANNEL_FEES
FROM {{ref('unit_forecasting_building_forecast')}}
WHERE FORECAST_VERSIONS = 'Live Pacing'
ORDER BY SNAPSHOT_DATE, COMBINED_BUILDING, "MONTH"