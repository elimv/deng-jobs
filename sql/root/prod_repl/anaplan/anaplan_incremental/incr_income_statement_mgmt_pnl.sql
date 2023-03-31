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
    ss_combined_versions_active_combined_versions,
    l4_cost_center,
    period,
    value,
    line_item,
    ingestion_timestamp as load_date
FROM
    {{ source('anaplan-airflow', 'sonder_prod_2_income_statement_snowflake_export_rep_mgmt_p_l') }}