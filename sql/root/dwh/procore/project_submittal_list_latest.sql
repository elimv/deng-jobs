{{
    config(
        materialized='view'
    )
}}

select * from {{ source('procore', 'project_submittal_list')}}
where ingestion_timestamp = ( select MAX(ingestion_timestamp) from {{ source('procore', 'project_submittal_list')}} )