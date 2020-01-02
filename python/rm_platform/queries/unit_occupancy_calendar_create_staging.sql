    create or replace table dwh.staging.unit_occupancy_calendar as
    (select * from rm_platform.rm_platform.unit_occupancy_calendar where 1=0);