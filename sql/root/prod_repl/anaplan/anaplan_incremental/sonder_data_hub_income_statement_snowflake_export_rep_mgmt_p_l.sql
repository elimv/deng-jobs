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
    _line_item,
    ss_combined_versions_active_combined_versions,
    l_4_cost_center,
    period,
    value,
    line_item,
    current_timestamp AS load_date
FROM
    {{ source('anaplan', 'sonder_data_hub_income_statement_snowflake_export_rep_mgmt_p_l') }}
WHERE {{ remove_fivetran_deleted_rows() }}