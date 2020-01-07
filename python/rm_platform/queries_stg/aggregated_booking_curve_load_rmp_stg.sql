    insert into rm_platform_staging.rm_platform.aggregated_booking_curve
    (
    select
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        dba,
        booking_count,
        unit_count,
        unit_list
    from dwh_dev.staging.aggregated_booking_curve
    );