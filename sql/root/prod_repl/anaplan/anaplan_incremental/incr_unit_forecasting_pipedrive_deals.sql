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
    ifnull(combined_versions,'') as combined_versions,
    pipedrive_deal_id,
    pipedrive_deal_id_code,
    value,
    ingestion_timestamp AS load_date
FROM
    {{ source('anaplan-airflow', 'sonder_prod_1_unit_forecasting_1_1_snowflake_export_pipedrive_deals') }}
