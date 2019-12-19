    create or replace table dwh.staging.booking_curve_per_unit as
    (select * from rm_platform_staging.rm_platform.booking_curve_per_unit where 1=0);