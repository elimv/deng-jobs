    insert into {{  rmp_db  }}.rm_platform.unit_occupancy_calendar
    (
    select
        target_date,
        dba,
        unit_id,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        internal_ref,
        occupancy_t_0,
        availability_t_0,
        occupancy_t_1,
        availability_t_1,
        occupancy_t_2,
        availability_t_2,
        occupancy_t_3,
        availability_t_3,
        occupancy_t_7,
        availability_t_7,
        occupancy_t_14,
        availability_t_14,
        data_freshness
    from {{ dwh_db  }}.staging.unit_occupancy_calendar
    );