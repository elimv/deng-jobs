    create or replace table dwh.staging.occupancy_snapshots as
    (select * from rm_platform.rm_platform.occupancy_snapshots where 1=0);