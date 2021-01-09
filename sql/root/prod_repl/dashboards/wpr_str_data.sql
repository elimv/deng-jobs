{{config(materialized="table")}}

SELECT
    case when markets = 'Phoenix AZ' then to_varchar('Phoenix')
    when markets = 'San Diego CA' then to_varchar('San Diego')
    when markets = 'San Francisco/San Mateo CA' then to_varchar('San Francisco')
    when markets = 'Denver CO' then to_varchar('Denver')
    when markets = 'Miami/Hialeah FL' then to_varchar('Miami')
    when markets = 'Orlando FL' then to_varchar('Orlando')
    when markets = 'Savannah GA' then to_varchar('Savannah')
    when markets = 'Chicago IL' then to_varchar('Chicago')
    when markets = 'Boston MA' then to_varchar('Boston')
    when markets = 'Detroit MI' then to_varchar('Detroit')
    when markets = 'Minneapolis/St Paul MN-WI' then to_varchar('Minneapolis')
    when markets = 'New York NY' then to_varchar('New York')
    when markets = 'Philadelphia PA-NJ' then to_varchar('Philadelphia')
    when markets = 'Nashville TN' then to_varchar('Nashville')
    when markets = 'Washington DC-MD-VA' then to_varchar('Washington D.C.')
    when markets = 'Seattle WA' then to_varchar('Seattle')
    when markets = 'Atlanta GA' then to_varchar('Atlanta')
    when markets = 'New Orleans LA' then to_varchar('New Orleans')
    when markets = 'Austin TX' then to_varchar('Austin')
    when markets = 'Dallas TX' then to_varchar('Dallas')
    when markets = 'Houston TX' then to_varchar('Houston')
    when markets = 'San Antonio TX' then to_varchar('San Antonio') else markets end Markets,
    classes,
    date(snapshot_date) as snapshot_date,
    rooms_supply as str_total_available_rooms,
    rooms_demand as str_booked_nights,
    rooms_revenue_lc as str_revenue,
    census_prop_count,
    census_room_count,
    round(rooms_occ,4) as rooms_occ,
    round(rooms_adr_lc,4) as rooms_adr_lc,
    round(rooms_revpar_lc,4) as rooms_revpar_lc
FROM {{source('str', 'hotel_market_daily')}}