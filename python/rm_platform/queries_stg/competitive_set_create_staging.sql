    create or replace table dwh.staging.competitive_set as
    (select * from rm_platform_staging.rm_platform.competitive_set where 1=0);