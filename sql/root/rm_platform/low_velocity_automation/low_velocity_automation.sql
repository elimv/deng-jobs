{{
    config(
        materialized='view'
    )
}}

select * from {{ source("low_velocity_automation", "low_velocity_automation")}}
qualify rank() over (order by ingestion_timestamp desc) = 1