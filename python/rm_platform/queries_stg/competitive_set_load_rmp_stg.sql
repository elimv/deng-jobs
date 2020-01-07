    insert into rm_platform_staging.rm_platform.competitive_set
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        distance_meters,
        distance_rank
    from dwh_dev.staging.competitive_set
    );