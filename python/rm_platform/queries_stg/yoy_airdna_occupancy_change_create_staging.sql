    create or replace table dwh.staging.yoy_airdna_occupancy_change as
    (select * from rm_platform_staging.rm_platform.yoy_airdna_occupancy_change where 1=0);