    create or replace table dwh.staging.aggregated_booking_curve as
    (select * from rm_platform.rm_platform.aggregated_booking_curve where 1=0);