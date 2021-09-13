{{
    config(
        materialized='view'
    )
}}

select * from {{ source('procore', 'project_details')}}
where ingestion_timestamp = ( select MAX(ingestion_timestamp) from {{ source('procore', 'project_details')}} )