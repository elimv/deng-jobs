    insert into {{  rmp_db  }}.rm_platform.competitive_set
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        distance_meters,
        distance_rank
    from {{ dwh_db  }}.staging.competitive_set
    );