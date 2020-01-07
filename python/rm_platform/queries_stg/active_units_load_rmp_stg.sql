    insert into rm_platform_staging.rm_platform.active_units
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
    from dwh_dev.staging.active_units
    );