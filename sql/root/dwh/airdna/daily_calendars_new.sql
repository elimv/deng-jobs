{{ config(
    materialized = 'incremental',
    unique_key = ['report_date', 'property_id', 'target_date'],
    incremental_strategy = 'merge'
) }}

with staging_daily_calendars_v3 as (
SELECT
    replace(property_id, 'abnb_', 'ab-') as property_id,
    date as target_date,
    status,
    booked_date,
    price_usd,
    price_native,
    currency,
    reservation_id,
    airbnb_property_id,
    vrbo_property_id as homeaway_property_id,
    REGEXP_SUBSTR(file_name,'\\d{4}-\\d{2}-\\d{2}') as report_date
FROM {{ source('airdna_v3_staging', 'daily_calendars_v3_staging') }}
)

select * from staging_daily_calendars_v3