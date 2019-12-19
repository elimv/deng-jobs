    create or replace table dwh.staging.booking_curve_inquiries as
    (select * from rm_platform_staging.rm_platform.booking_curve_inquiries where 1=0);