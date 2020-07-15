    insert into {{  rmp_db  }}.rm_platform.ucid_translation
    (
    select
        sonder_ucid,
        airdna_id
    from {{ dwh_db  }}.staging.ucid_translation
    );