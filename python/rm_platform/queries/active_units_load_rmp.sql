    insert into {{ rmp_db }}.rm_platform.active_units
    (
    select
        unit_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        building_id,
        br_count,
        internal_ref,
        address,
        location_id
    from {{ dwh_db }}.staging.active_units
    );