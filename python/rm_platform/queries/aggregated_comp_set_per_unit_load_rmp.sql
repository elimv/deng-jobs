    insert into {{  rmp_db  }}.rm_platform.aggregated_comp_set_per_unit
    (
    select
        unit_id,
        internal_ref,
        to_date(to_date(target_date)::timestamp_ntz) as target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from {{ dwh_db  }}.staging.aggregated_comp_set_per_unit
    );