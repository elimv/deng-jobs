{{
    config(
        materialized='incremental', --Table, as long as dbt run reloads table each time
        unique_key='id' 
    )
}}
SELECT DISTINCT
id
,name as city_name
,lat as latitude
,lng as longitude
,created_at
,country
,timezone
,currency as currency_code
FROM {{core('cities')}}
