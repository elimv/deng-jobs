{{
    config(
        materialized='view'
    )
}}

select * from {{ source('procore', 'workflow')}}
where ingestion_timestamp = ( select MAX(ingestion_timestamp) from {{ source('procore', 'workflow')}} )