{{
    config(
        materialized='incremental'
        ,incremental_strategy='delete+insert'
        ,unique_key='ss_combined_versions_active_combined_versions'
        ,on_schema_change='append_new_columns'
        ,schema='incremental'
    )
}}

SELECT
    model_id,
    line_item,
    ss_combined_versions_active_combined_versions,
    l_5_unit,
    l_5_unit_code,
    period,
    value,
    current_timestamp AS load_date
FROM
    {{ source('anaplan', 'sonder_prod_2_income_statement_snowflake_export_unit_p_l') }}
WHERE {{ remove_fivetran_deleted_rows() }}