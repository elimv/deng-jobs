    insert into rm_platform.rm_platform.competitive_set
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        distance_meters,
        distance_rank
    from dwh.staging.competitive_set
    );