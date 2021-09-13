{{
    config(
        materialized='view'
    )
}}

select * from {{ source('procore', 'project_submittal')}}
where ingestion_timestamp = ( select MAX(ingestion_timestamp) from {{ source('procore', 'project_submittal')}} )