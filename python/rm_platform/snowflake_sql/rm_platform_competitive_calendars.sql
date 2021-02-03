with active_units as
(
select
    pub.id as unit_id,
    pub.neighborhood,
    pro.neighborhood_id,
    pub.city,
    pro.city_id,
    pro.building_id,
    pub.br_count,
    pub.internal_ref,
    pub.address_adj as address,
    sha1(concat(address_adj, concat(pub.city, concat(pub.br_count, pro.sleeps)))) as location_id
from {{ prod_repl_db }}.dashboards.units_derived pub
inner join {{ prod_repl_db }}.flatbook.units pro on pub.id = pro.id
where pub.life_status in ('complete','on_boarding')
    and pro.bookable_at is not null
    and pro.corporate_sales_booking = FALSE
),

locations_with_coo as
(
select
    avg(latitude) as lat,
    avg(longitude) as long,
    count(*) as unit_count,
    listagg(distinct unit_id,';') as unit_list,
    units_derived.city,
    address_adj as address,
    units.br_count,
    units.sleeps,
    max(units_derived.currency) as currency,
    sha1(concat(address_adj, concat(units_derived.city, concat(units.br_count, units.sleeps)))) as location_id
from active_units
join {{ prod_repl_db }}.dashboards.units_derived on active_units.unit_id = units_derived.id
join {{ prod_repl_db }}.flatbook.units using (id)
group by
    units_derived.city,
    address_adj,
    units.br_count,
    units.sleeps
),

comp_candidates as
(
select *
from (
     select *
            , row_number() over(partition by location_id order by distance_meters) as distance_rank
     from (
            select u.city
                , unit_list
                , location_id
                , ltrim(pl.property_id, 'ab-') as comp_airdna_id
                , u.br_count as unit_br_count
                , coalesce(pl.bedrooms, 0) as comp_br_count
                , u.sleeps as unit_sleeps
                , pl.max_guests as comp_sleeps
                , u.lat as unit_latitude
                , pl.latitude as comp_latitude
                , u.long as unit_longitude
                , pl.longitude as comp_longitude
                , pl.neighborhood as comp_local_area
                --even though the udf below is created and working in snowflake, it doesn't work when run through sqlalchemy so hardcoded definition
                --, f_great_circle_distance(u.lat, u.long, pl.latitude, pl.longitude) as distance_meters
                ,(2 * 6373000 * ASIN(SQRT(POWER(SIN(RADIANS((pl.latitude - u.lat) / 2)),2) + COS(RADIANS(u.lat)) * COS(RADIANS(pl.latitude)) * POWER(SIN(RADIANS((pl.longitude - u.long) / 2)),2)))) as distance_meters
            from locations_with_coo u
            join {{ dwh_db }}.airdna.daily_properties_new_latest pl
                on pl.listing_type = 'Entire home/apt'
                and u.currency=pl.currency_native
                and pl.minimum_stay <= 4
                and pl.number_of_reviews > 5
                and pl.rating_overall > 60
                and least(coalesce(u.br_count, 0), 4) = least(coalesce(pl.bedrooms, 0), 4)
                and abs(u.lat - pl.latitude) + abs(u.long - pl.longitude) < 1
                and datediff(day, pl.last_scraped_date, current_date ) < 30 -- We skip dead comparables
                and pl.amenities is not null --We skip properties without amenities informations
                and pl.property_id like 'ab-%'
            left join {{ prod_repl_db }}.flatbook.units is_sonder
                on pl.property_id = concat('ab-',cast(is_sonder.airbnb_id as string))
            where is_sonder.id is null
          ) raw_distances
      ) ranked_distances
where distance_rank <= 100
),

--old competitive_set table
competitive_set as
(
select
    unit_id,
    1 as comp_weight,
    concat('AIR_', comp_airdna_id) as sonder_ucid,
    distance_meters,
    distance_rank
from comp_candidates
join active_units using (location_id)
),

--old ucid_translation table
ucid_translation as
(
select distinct
    sonder_ucid,
    concat('ab-',substring(sonder_ucid, 5)) as airdna_id
from competitive_set
where sonder_ucid LIKE 'AIR_%'
),

--old competitive_calendars table
competitive_calendars as
(
select
    unit_id,
    comp_weight,
    sonder_ucid,
    target_date,
    cl.report_date AS snapshot_date,
    case when status='R' then 1 else 0 end as is_occupied,
    case when status in ('R','A') then 1 else 0 end as is_available,
    price_native as price,
    coalesce(cl.currency_native, 'USD') as currency,
    'AIRBNB_AIRDNA' as comp_type,
    bedrooms as br_count,
    max_guests as sleep_count,
    status
from competitive_set cs join ucid_translation using (sonder_ucid)
join {{ dwh_db }}.airdna.daily_calendars_new_latest cl on airdna_id is not null and airdna_id = cl.property_id
    and target_date >= current_date and datediff(day, current_date, target_date) < 366
join {{ dwh_db }}.airdna.daily_properties_new_latest pl on pl.property_id = cl.property_id
)

select
    cc.unit_id,
    u.city_id,
    comp_weight,
    sonder_ucid,
    target_date,
    snapshot_date,
    is_occupied,
    is_available,
    nvl(price,0) as price
from competitive_calendars cc
join {{ prod_repl_db }}.flatbook.units u on u.id = cc.unit_id
where status != 'B'
