SELECT
    replace(markets, ',') as markets,
    classes,
    to_date(to_char(left(datety,4)||'-'||substring(datety,5,2)||'-'||right(datety,2)))::timestamp_ntz as snapshot_date,
    rooms_supplyty as rooms_supply,
    rooms_demandty as rooms_demand,
    rooms_revenuety as rooms_revenue_lc,
    census_prop_countty as census_prop_count,
    census_room_countty as census_room_count,
    rooms_occty as rooms_occ,
    rooms_adrty as rooms_adr_lc,
    rooms_revparty as rooms_revpar_lc
FROM {{ dwh_db }}.smith_travel_research.hotel_market_daily_raw