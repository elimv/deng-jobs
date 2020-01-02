    create or replace table dwh.staging.active_units as
    (select * from rm_platform.rm_platform.active_units where 1=0);