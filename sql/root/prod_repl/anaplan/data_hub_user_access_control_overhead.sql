{{
    config(
        materialized="table"
    )
}}


SELECT 
     src.users
    , src.l4_cost_center
    , src.value
FROM {{ source('anaplan-airflow', 'sonder_data_hub_sonder_data_hub_snowflake_export_user_access_control_overhead') }} as src
WHERE
    src.l4_cost_center IS NOT null 
    AND src.value ilike 'true'
    AND src.line_item ilike 'CC Access'
ORDER BY src.l4_cost_center , src.users