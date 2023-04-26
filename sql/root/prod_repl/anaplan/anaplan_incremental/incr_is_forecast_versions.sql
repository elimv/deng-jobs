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
    line_item,
    IFNULL(combined_versions,'') as combined_versions,
    value,
    ingestion_timestamp AS load_date
FROM
    {{ source('anaplan-airflow', 'sonder_prod_2_income_statement_snowflake_export_combined_versions_information') }}