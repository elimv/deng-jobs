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
    pipedrive_deal_id,
    pipedrive_deal_id_code,
    value,
    current_timestamp AS load_date
FROM
    {{ source('anaplan', 'sonder_prod_1_unit_forecasting_1_1_snowflake_export_pipedrive_deals') }}
WHERE {{ remove_fivetran_deleted_rows() }}

-- The static file can be removed after the first load
UNION ALL

SELECT
    model_id,
    line_item,
    combined_versions,
    pipedrive_deal_id,
    value,
    to_timestamp('04/01/2022') AS load_date
FROM
    {{ source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_pipedrive_deals_010422') }}
WHERE combined_versions NOT IN (
    SELECT DISTINCT combined_versions FROM
        {{ source('anaplan', 'sonder_prod_1_unit_forecasting_1_1_snowflake_export_pipedrive_deals') }}
        WHERE {{ remove_fivetran_deleted_rows() }}
)
AND {{ remove_fivetran_deleted_rows() }}

