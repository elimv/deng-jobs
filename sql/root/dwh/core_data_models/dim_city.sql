{{
    config(
        materialized="table",
        unique_key='id',
        schema="staging",
        post_hook=["alter table {{this}} swap with core_data_models.{{this.table}}"]
    )
}}

SELECT DISTINCT
id
,name as city_name
,lat as latitude
,lng as longitude
,created_at as created_timestamp
,country
,timezone
,currency as currency_code
FROM {{source('flatbook', 'cities')}}
where name not ilike 'north pole'
