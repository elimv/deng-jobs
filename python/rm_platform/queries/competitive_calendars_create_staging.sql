    create or replace table dwh.staging.competitive_calendars as
    (select * from rm_platform.rm_platform.competitive_calendars where 1=0);