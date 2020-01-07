    insert into rm_platform_staging.rm_platform.booking_curve_inquiries
    (
    select
        unit_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        inquiries_id,
        days_before_start,
        days_before_end
    from dwh_dev.staging.booking_curve_inquiries
    );