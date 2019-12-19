    create or replace table dwh.staging.aggregated_comp_set_per_unit as
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);