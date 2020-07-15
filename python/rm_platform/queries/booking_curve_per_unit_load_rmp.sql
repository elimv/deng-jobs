    insert into {{  rmp_db  }}.rm_platform.booking_curve_per_unit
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
    from {{ dwh_db  }}.staging.booking_curve_per_unit
    );