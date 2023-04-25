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
    combined_unit,
    combined_unit_code,
    period,
    value,
    ingestion_timestamp AS load_date
FROM
    {{ source('anaplan-airflow', 'sonder_prod_1_unit_forecasting_1_1_unit_forecasts_export') }}
