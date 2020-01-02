    create or replace table dwh.staging.ucid_translation as
    (select * from rm_platform.rm_platform.ucid_translation where 1=0);