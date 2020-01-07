    insert into rm_platform_staging.rm_platform.occupancy_snapshots
    (
    select
        target_date,
        unit_id,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        internal_ref,
        inquiries_id,
        internal_holds_id,
        lease_inquiries_id,
        internal_inquiry,
        day_available,
        day_booked,
        snapshot_date
    from dwh_dev.staging.occupancy_snapshots
    );