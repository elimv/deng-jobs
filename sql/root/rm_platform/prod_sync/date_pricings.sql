{{
    config(
        materialized='table'
    )
}}

select
    id,
    unit_id,
    price_dt,
    price,
    created_at,
    updated_at,
    min_night_stay
from {{source('flatbook', 'date_pricings')}}