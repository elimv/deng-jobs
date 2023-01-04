{{
    config(
        materialized='incremental'
        ,incremental_strategy='delete+insert'
        ,unique_key='snapshot_version'
        ,on_schema_change='append_new_columns'
        ,schema='incremental'
    )
}}

SELECT
    line_item,
    snapshot_version,
    building,
    period,
    value,
    current_timestamp AS load_date
FROM
    {{ source ( 'anaplan','sonder_prod_1_unit_forecasting_1_1_snowflake_export_building_overrides_naive_fcst_snap')}}
WHERE {{ remove_fivetran_deleted_rows() }}