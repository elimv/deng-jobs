{{
    config(
        materialized='view'
    )
}}

select * from {{ source("otai_mapping", "otai_mapping")}}
qualify rank() over (order by ingestion_timestamp desc)=1