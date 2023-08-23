{{
    config(
        materialized='incremental'
        ,unique_key=['timestamp', 'internal_ref']
        ,on_schema_change='append_new_columns'
        ,full_refresh = false
    )
}}

SELECT
   *
FROM
    {{ source('google_sheets', 'unit_inspection_new') }}
{% if is_incremental() %}
WHERE timestamp::timestamp > (SELECT MAX(timestamp::timestamp) FROM {{ this }})
{% endif %}