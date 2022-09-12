{{config(materialized="table")}}

with str_market_to_city as (
SELECT
    markets as str_market,
    case when lower(trim(markets)) = 'amsterdam'        then 'Amsterdam'
         when lower(trim(markets)) = 'atlanta ga'       then 'Atlanta'
         when lower(trim(markets)) = 'austin tx'        then 'Austin'
         when lower(trim(markets)) = 'barcelona'        then 'Barcelona'                        
         when lower(trim(markets)) = 'boston ma'        then 'Boston'
         when lower(trim(markets)) = 'charleston sc'    then 'Charleston'
         when lower(trim(markets)) = 'chicago il'       then 'Chicago'
         when lower(trim(markets)) = 'dallas tx'        then 'Dallas'
         when lower(trim(markets)) = 'denver co'        then 'Denver'
         when lower(trim(markets)) = 'detroit mi'       then 'Detroit'
         when lower(trim(markets)) = 'dubai'            then 'Dubai'
         when lower(trim(markets)) = 'dublin'           then 'Dublin'
         when lower(trim(markets)) = 'edinburgh'        then 'Edinburgh'
         when lower(trim(markets)) = 'glasgow'          then 'Glasgow'
         when lower(trim(markets)) = 'houston tx'       then 'Houston'
         when lower(trim(markets)) = 'london'           then 'London'
         when lower(trim(markets)) = 'los angeles ca'   then 'Los Angeles'                         
         when lower(trim(markets)) = 'madrid'           then 'Madrid'
         when lower(trim(markets)) = 'mexico city'      then 'Mexico City'
         when lower(trim(markets)) = 'miami fl'         then 'Miami'
         when lower(trim(markets)) = 'miami/hialeah fl' then 'Miami'
         when lower(trim(markets)) = 'milan'            then 'Milan'
         when lower(trim(markets)) = 'minneapolis mn'   then 'Minneapolis'
         when lower(trim(markets)) = 'minneapolis/st paul mn-wi' then 'Minneapolis'
         when lower(trim(markets)) = 'montreal'         then 'Montreal'
         when lower(trim(markets)) = 'nashville tn'     then 'Nashville'
         when lower(trim(markets)) = 'new orleans la'   then 'New Orleans'
         when lower(trim(markets)) = 'new york ny'      then 'New York City'
         when lower(trim(markets)) = 'nice'             then 'Nice'
         when lower(trim(markets)) = 'ottawa-gatineau'  then 'Ottawa'
         when lower(trim(markets)) = 'orlando fl'       then 'Orlando'
         when lower(trim(markets)) = 'palm springs ca'  then 'Palm Springs'
         when lower(trim(markets)) = 'paris'            then 'Paris'
         when lower(trim(markets)) = 'philadelphia pa'  then 'Philadelphia'
         when lower(trim(markets)) = 'philadelphia pa-nj' then 'Philadelphia'
         when lower(trim(markets)) = 'phoenix az'       then 'Phoenix'
         when lower(trim(markets)) = 'rome'             then 'Rome'
         when lower(trim(markets)) = 'san antonio tx'   then 'San Antonio'
         when lower(trim(markets)) = 'san diego ca'     then 'San Diego'
         when lower(trim(markets)) = 'san francisco/san mateo ca' then 'San Francisco'
         when lower(trim(markets)) = 'savannah ga'      then 'Savannah'
         when lower(trim(markets)) = 'seattle wa'       then 'Seattle'
         when lower(trim(markets)) = 'toronto'          then 'Toronto'
         when lower(trim(markets)) = 'vancouver'        then 'Vancouver'
         when lower(trim(markets)) = 'venice area'      then 'Venice'
         when lower(trim(markets)) = 'washington dc'    then 'Washington D.C.'
         when lower(trim(markets)) = 'washington dc-md-va' then 'Washington D.C.' else NULL end as sonder_city
FROM {{source('str', 'hotel_market_daily')}}
)

SELECT distinct
    m.str_market,
    c.id as sonder_city_id,
    m.sonder_city
FROM str_market_to_city m
LEFT JOIN {{source('flatbook', 'cities')}} c ON m.sonder_city = c.name
