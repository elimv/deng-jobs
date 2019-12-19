    create or replace table dwh.staging.active_units as
    (select * from rm_platform_staging.rm_platform.active_units where 1=0);