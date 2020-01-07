    insert into rm_platform_staging.rm_platform.booking_curve_per_unit
    (
    select
        unit_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        dba,
        booking_counter
    from dwh_dev.staging.booking_curve_per_unit
    );