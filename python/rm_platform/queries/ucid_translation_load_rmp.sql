    insert into rm_platform.rm_platform.ucid_translation
    (
    select
        sonder_ucid,
        airdna_id
    from dwh.staging.ucid_translation
    );