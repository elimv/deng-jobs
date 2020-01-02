    create or replace table dwh.staging.aggregated_comp_set_per_unit_1000 as
    (select * from rm_platform.rm_platform.aggregated_comp_set_per_unit where 1=0);