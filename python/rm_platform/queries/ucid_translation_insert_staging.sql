    insert into {{ dwh_db  }}.staging.ucid_translation
    (
    select distinct
        sonder_ucid,
        concat('ab-',substring(sonder_ucid, 5)) as airdna_id
    from {{  rmp_db  }}.rm_platform.competitive_set
    where sonder_ucid LIKE 'AIR_%'
    )