{{
    config(
        materialized='incremental'
        ,incremental_strategy='delete+insert'
        ,unique_key='combined_version'
        ,on_schema_change='append_new_columns'
        ,schema='incremental'
    )
}}

SELECT
    model_id,
    line_item,
    value,
    combined_version,
    current_timestamp AS load_date
FROM
    {{ source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_combined_versions_information') }}
WHERE {{ remove_fivetran_deleted_rows() }}

-- The static file can be removed after the first load
UNION ALL

SELECT
    model_id,
    line_item,
    value,
    combined_version,
    to_timestamp('04/01/2022') AS load_date
FROM
    {{ source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_combined_versions_information_010422') }}
WHERE combined_version NOT IN (
    SELECT DISTINCT combined_version FROM
        {{ source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_combined_versions_information') }}
        WHERE {{ remove_fivetran_deleted_rows() }}
)
AND {{ remove_fivetran_deleted_rows() }}
