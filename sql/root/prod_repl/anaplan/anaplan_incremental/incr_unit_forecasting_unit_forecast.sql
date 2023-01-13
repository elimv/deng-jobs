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
    combined_unit,
    combined_unit_code,
    period,
    value,
    current_timestamp AS load_date
FROM
    {{ source('anaplan', 'sonder_prod_1_unit_forecasting_1_1_unit_forecasts_export') }}
WHERE {{ remove_fivetran_deleted_rows() }}

