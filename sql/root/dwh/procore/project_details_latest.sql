{{
    config(
        materialized='view'
    )
}}

select * from dwh.procore.project_details
where ingestion_timestamp = ( select MAX(ingestion_timestamp) from dwh.procore.project_details )