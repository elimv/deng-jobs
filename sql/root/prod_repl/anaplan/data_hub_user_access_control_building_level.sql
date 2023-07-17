{{
    config(
        materialized="table"
    )
}}


SELECT 
     src.users
    , src.l5_building
    , src.value
FROM {{ source('anaplan-airflow', 'sonder_data_hub_sonder_data_hub_snowflake_export_user_access_control_building_level') }} as src
WHERE
    src.l5_building IS NOT null 
    AND src.value ilike 'true'
    AND src.line_item ilike 'Building Access'
ORDER BY src.l5_building , src.users