    create or replace table dwh.staging.occupancy_snapshots as
    (select * from rm_platform_staging.rm_platform.occupancy_snapshots where 1=0);