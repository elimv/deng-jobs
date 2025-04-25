{{ config(
    materialized = 'incremental',
    unique_key = ['report_date', 'property_id'],
    incremental_strategy = 'merge'
) }}

with cleaned_airdna_v3_staging as (
    select 
        replace(property_id, 'abnb_', 'ab-') as property_id,
        listing_title,
        property_type,
        listing_type,
        created_date,
        last_scraped_date,
        country,
        state,
        city,
        postal_code as zipcode,
        neighborhood,
        metropolitan_statistical_area,
        currency as currency_native,
        adr_usd as average_daily_rate_usd,
        adr_native as average_daily_rate_native,
        revenue_ltm_usd as annual_revenue_ltm_usd,
        revenue_ltm_native as annual_revenue_ltm_native,
        occupancy_rate_ltm,
        number_of_bookings_ltm,
        number_of_reviews,
        bedrooms,
        bathrooms,
        max_guests,
        last_calendar_update as calendar_last_updated,
        response_rate,
        null as response_time_min,  -- not available in new schema
        airbnb_superhost as superhost,
        cancellation_policy,
        null as security_deposit_usd,  -- not available in new schema
        null as security_deposit_native,  -- not available in new schema
        cleaning_fee_usd,
        cleaning_fee_native,
        null as extra_people_fee_usd,  -- not available in new schema
        null as extra_people_fee_native,  -- not available in new schema
        null as published_nightly_rate,  -- not available in new schema
        null as published_monthly_rate,  -- not available in new schema
        null as published_weekly_rate,  -- not available in new schema
        property_manager as integrated_property_manager,
        check_in as check_in_time,
        check_out as checkout_time,
        minimum_stay,
        count_reservation_days_ltm,
        count_available_days_ltm,
        count_blocked_days_ltm as count_bloked_days_ltm,
        number_of_photos,
        instantbook as instantbook_enabled,
        listing_url,
        listing_main_image_url,
        listing_images,
        latitude,
        longitude,
        case when exact_location = true then 'true' else 'false' end as exact_loaction,
        overall_rating as rating_overall,
        communication_rating as rating_communication,
        accuracy_rating as rating_accuracy,
        cleanliness_rating as rating_cleanliness,
        checkin_rating as rating_checkin,
        location_rating as rating_location,
        value_rating as rating_value,
        pets_allowed,
        amenities,
        license,
        airbnb_property_id,
        airbnb_host_id as host_id,
        vrbo_property_id as homeaway_property_id,
        vrbo_host_id as homeaway_host_id,
        null as parsed_amenity, -- not available in new schema
        REGEXP_SUBSTR(file_name,  'property_v3_(\\d{4}-\\d{2}-\\d{2})\\.csv', 1, 1, 'e', 1) as report_date,
        (REGEXP_REPLACE(LOWER(city), '\\.| |[0-9]', '')) as market
    from {{ source('airdna_v3_staging', 'daily_properties_v3_staging') }}
),

deduped_airdna_v3_staging as (
 select *
    from (
        select *,
               row_number() over (
                   partition by property_id, report_date
                   order by last_scraped_date desc
               ) as row_num
        from cleaned_airdna_v3_staging
    )
    where row_num = 1
),

staging_daily_properties_v3 as (
SELECT
    property_id,
    listing_title,
    property_type,
    listing_type,
    created_date,
    last_scraped_date,
    country,
    state,
    city,
    zipcode,
    neighborhood,
    metropolitan_statistical_area,
    currency_native,
    average_daily_rate_usd,
    average_daily_rate_native,
    annual_revenue_ltm_usd,
    annual_revenue_ltm_native,
    occupancy_rate_ltm,
    number_of_bookings_ltm,
    number_of_reviews,
    bedrooms,
    bathrooms,
    max_guests,
    calendar_last_updated,
    response_rate,
    null as response_time_min,  -- not available in new schema
    null as homeaway_premier_partner,
    superhost,
    cancellation_policy,
    null as security_deposit_usd,  -- not available in new schema
    null as security_deposit_native,  -- not available in new schema
    cleaning_fee_usd,
    cleaning_fee_native,
    null as extra_people_fee_usd,  -- not available in new schema
    null as extra_people_fee_native,  -- not available in new schema
    null as published_nightly_rate,  -- not available in new schema
    null as published_monthly_rate,  -- not available in new schema
    null as published_weekly_rate,  -- not available in new schema
    null as homeaway_location_type,
    null as airbnb_property_plus,
    null as airbnb_home_collection,
    integrated_property_manager,
    check_in_time,
    checkout_time,
    minimum_stay,
    count_reservation_days_ltm,
    count_available_days_ltm,
    count_bloked_days_ltm,
    number_of_photos,
    instantbook_enabled,
    listing_url,
    listing_main_image_url,
    listing_images,
    latitude,
    longitude,
    exact_loaction,
    rating_overall,
    rating_communication,
    rating_accuracy,
    rating_cleanliness,
    rating_checkin,
    rating_location,
    rating_value,
    pets_allowed,
    amenities,
    license,
    airbnb_property_id,
    host_id,
    homeaway_property_id,
    homeaway_host_id,
    null as homeaway_property_manager_id,
    null as parsed_amenity, -- not available in new schema
    report_date,
    market
FROM deduped_airdna_v3_staging
)

select * from staging_daily_properties_v3