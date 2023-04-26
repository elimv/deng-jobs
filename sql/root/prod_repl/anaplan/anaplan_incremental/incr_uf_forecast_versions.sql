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
    line_item,
    value,
    IFNULL(combined_version,'') as combined_version,
    ingestion_timestamp AS load_date
FROM
    {{ source('anaplan-airflow', 'sonder_prod_1_unit_forecasting_1_1_snowflake_export_combined_versions_information') }}
