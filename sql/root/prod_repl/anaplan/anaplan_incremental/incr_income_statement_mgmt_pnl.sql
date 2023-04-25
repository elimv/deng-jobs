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
    IFNULL( combined_versions , '') as combined_versions,
    l4_cost_center,
    period,
    value,
    line_item,
    ingestion_timestamp as load_date
FROM
    {{ source('anaplan-airflow', 'sonder_prod_2_income_statement_snowflake_export_rep_mgmt_p_l') }}