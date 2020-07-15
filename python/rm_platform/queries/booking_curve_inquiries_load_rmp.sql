    insert into {{  rmp_db  }}.rm_platform.booking_curve_inquiries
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
    from {{ dwh_db  }}.staging.booking_curve_inquiries
    );