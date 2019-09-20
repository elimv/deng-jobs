{{
    config(
        materialized='incremental',
        unique_key='id' 
    )
}}
SELECT DISTINCT
id
,name as city_name
,lat as latitude
,lng as longitude
,created_at
,updated_at
,country
,timezone
,currency as currency_code
FROM flatbook.cities

{% if is_incremental() %}
  and updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }}) 
{% endif %}