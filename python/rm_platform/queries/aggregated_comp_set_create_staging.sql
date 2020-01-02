    create or replace table dwh.staging.aggregated_comp_set as
    (select * from rm_platform.rm_platform.aggregated_comp_set where 1=0);