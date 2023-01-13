{{
    config(
        materialized='incremental'
        ,incremental_strategy='delete+insert'
        ,unique_key='combined_versions'
        ,on_schema_change='append_new_columns'
        ,schema='incremental'
    )
}}

SELECT
    model_id,
    line_item,
    combined_versions,
    unit,
    unit_code,
    value,
    current_timestamp AS load_date
FROM
    {{ source('anaplan', 'sonder_prod_1_unit_forecasting_1_1_snowflake_export_units_master') }}
WHERE {{ remove_fivetran_deleted_rows() }}


