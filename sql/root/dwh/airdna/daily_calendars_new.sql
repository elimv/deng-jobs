{{ config(
    materialized = 'incremental',
    unique_key = ['report_date', 'property_id', 'target_date'],
    incremental_strategy = 'merge'
) }}

with cleaned_airdna_v3_staging as (
    select 
        replace(property_id, 'abnb_', 'ab-') as property_id,
        date as target_date,
        status,
        booked_date,
        price_usd,
        price_native,
        currency as currency_native,
        reservation_id,
        airbnb_property_id,
        vrbo_property_id as homeaway_property_id,
        REGEXP_SUBSTR(file_name,'\\d{4}-\\d{2}-\\d{2}') as report_date
    from {{ source('airdna_v3_staging', 'daily_calendars_v3_staging') }}
)

deduped_airdna_v3_staging as (
 select *
    from (
        select *,
               row_number() over (
                   partition by property_id, target_date, report_date  -- define your uniqueness logic
                   order by price_usd
               ) as row_num
        from cleaned_airdna_v3_staging
    where row_num = 1;
)

staging_daily_calendars_v3 as (
SELECT
    property_id,
    target_date,
    status,
    booked_date,
    price_usd,
    price_native,
    currency as currency_native,
    reservation_id,
    airbnb_property_id,
    vrbo_property_id as homeaway_property_id,
    report_date
FROM deduped_airdna_v3_staging
)

select * from staging_daily_calendars_v3