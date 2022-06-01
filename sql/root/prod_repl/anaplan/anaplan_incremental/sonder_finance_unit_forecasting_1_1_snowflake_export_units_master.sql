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
    value,
    combined_version,
    ss_combined_versions,
    current_timestamp AS load_date
FROM
    {{ source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_units_master') }}
WHERE {{ remove_fivetran_deleted_rows() }}

-- The static file can be removed after the first load
UNION ALL

SELECT
    model_id,
    line_item,
    combined_versions,
    unit,
    value,
    combined_version,
    ss_combined_versions,
    to_timestamp('04/01/2022') AS load_date
FROM
    {{ source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_units_master_010422') }}
WHERE combined_versions NOT IN (
    SELECT DISTINCT combined_versions FROM
        {{ source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_units_master') }}
)
AND {{ remove_fivetran_deleted_rows() }}
