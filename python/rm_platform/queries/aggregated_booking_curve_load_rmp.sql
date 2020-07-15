    insert into {{  rmp_db  }}.rm_platform.aggregated_booking_curve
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
    from {{ dwh_db  }}.staging.aggregated_booking_curve
    );