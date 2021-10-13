{{
    config(
        materialized="table",
        tags=["revenue_dashboard"]
    )
}}

SELECT
    m.sonder_city as markets,
    h.classes,
    date(h.snapshot_date) as snapshot_date,
    h.rooms_supply as str_total_available_rooms,
    h.rooms_demand as str_booked_nights,
    h.rooms_revenue_lc as str_revenue,
    h.census_prop_count,
    h.census_room_count,
    round(h.rooms_occ,4) as rooms_occ,
    round(h.rooms_adr_lc,4) as rooms_adr_lc,
    round(h.rooms_revpar_lc,4) as rooms_revpar_lc
FROM {{source('str', 'hotel_market_daily')}} h
LEFT JOIN {{source('str', 'str_market_mapping')}} m ON h.markets = m.str_market