    insert into rm_platform_staging.rm_platform.ucid_translation
    (
    select
        sonder_ucid,
        airdna_id
    from dwh_dev.staging.ucid_translation
    );