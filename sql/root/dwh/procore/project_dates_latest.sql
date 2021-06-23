{{
    config(
        materialized='view'
    )
}}

select * from dwh.procore.project_dates
where ingestion_timestamp = ( select MAX(ingestion_timestamp) from dwh.procore.project_dates )