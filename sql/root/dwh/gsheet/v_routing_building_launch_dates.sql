{{
    config(
        materialized='view'
    )
}}

select * from {{ source("routing_building_launch_dates", "routing_building_launch_dates")}}
qualify rank() over (order by ingestion_timestamp desc)=1