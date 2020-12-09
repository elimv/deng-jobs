WITH occ_snapshot_max_fresh as
(
SELECT max(snapshot_date) as freshness
FROM rm_platform.occupancy_snapshots
),

unit_occ_cal_max_fresh as
(
SELECT max(data_freshness) as freshness
FROM rm_platform.unit_occupancy_calendar
),

flatbook_units as
(
SELECT max(load_date) as max_load_date
FROM flatbook.units
),

flatbook_buildings as
(
SELECT max(load_date) as max_load_date
FROM flatbook.buildings
),

flatbook_cities as
(
SELECT max(load_date) as max_load_date
FROM flatbook.cities
),

flatbook_date_pricings as
(
SELECT max(load_date) as max_load_date
FROM flatbook.date_pricings
),

city_filter_set as 
(
SELECT item_id::numeric as city_id
FROM rm_platform.rmp_item_list
WHERE notes like '%hold_adjustment%' and item_grain = 'CITY'
),

occ_snapshots as (
 SELECT
    o.snapshot_date,
    o.target_date,
    (o.target_date::date - o.snapshot_date::date)::numeric as dba,
    b.city_id,
    c.name as city,
    b.internal_ref as internal_ref,
    u.br_count,
    count(o.unit_id) as unit_count,
    count(case when o.day_available = 1 then o.unit_id end) as bookable_days_t0,
    count(case when o.day_available = 1 and o.day_booked = 0 then o.unit_id end) as unbooked_rooms
 FROM rm_platform.occupancy_snapshots o
 JOIN flatbook.units u ON o.unit_id = u.id
 JOIN flatbook.buildings b ON u.building_id = b.id
 JOIN flatbook.cities c ON b.city_id = c.id
 WHERE 1=1
    and o.snapshot_date >= (SELECT freshness FROM occ_snapshot_max_fresh) + INTERVAL '-1 day'
    and u.load_date = (SELECT max_load_date FROM flatbook_units)
    and b.load_date = (SELECT max_load_date FROM flatbook_buildings)
    and c.load_date = (SELECT max_load_date FROM flatbook_cities)
    and o.target_date <= '2020-12-31'
    and u.br_count in (0,1,2,3,4,5)
 GROUP BY 1,2,3,4,5,6,7
),

aggregation_table as
(SELECT
    o.*,
    LAG(bookable_days_t0,1) over (partition by o.internal_ref,o.br_count, o.target_date order by snapshot_date) as bookable_days_t1
FROM occ_snapshots o),

bookable_day_overview as (
SELECT
    snapshot_date,
    target_date,
    dba,
    internal_ref,
    br_count,
    unit_count,
    city,
    city_id,
    unbooked_rooms,
    (bookable_days_t0 - bookable_days_t1) as bookable_days_t1
FROM aggregation_table
WHERE snapshot_date = (SELECT freshness FROM occ_snapshot_max_fresh)
  and target_date <= '2020-12-31'
  and br_count in (0,1,2,3,4,5)
),

price_overview as (
  SELECT
    b.target_date,
    b.snapshot_date,
    b.dba,
    b.city,
    b.internal_ref,
    b.br_count,
    a.unbooked_room_min,
    b.bookable_days_t1,
    a.bookable_delta_lower,
    a.bookable_delta_upper,
    a.price_change_upper,
    a.price_change_lower,
    round((a.price_change_lower + (a.price_change_upper - a.price_change_lower)/(a.bookable_delta_upper - a.bookable_delta_lower)*(b.bookable_days_t1 - a.bookable_delta_lower))::numeric,4) as price_change
  FROM bookable_day_overview b
  JOIN rm_platform.availability_change_automation a ON b.unbooked_rooms >= a.unbooked_room_min
  where b.unbooked_rooms <= a.unbooked_room_max
      and b.dba >= a.dba_lower
      and b.dba <= a.dba_upper
      and b.bookable_days_t1 >= a.bookable_delta_lower
      and b.bookable_days_t1 < a.bookable_delta_upper
),

current_price as (
  SELECT
    dp.unit_id,
    dp.price_dt as target_date,
    dp.price
  FROM flatbook.date_pricings dp
  JOIN (SELECT
            p.unit_id,
            p.price_dt as target_date,
            max(p.created_at) as last_updated
        FROM flatbook.date_pricings p
        WHERE p.load_date = (SELECT max_load_date FROM flatbook_date_pricings)
        GROUP BY 1,2) l ON dp.unit_id = l.unit_id and dp.price_dt = l.target_date and dp.created_at = l.last_updated
  WHERE dp.load_date = (SELECT max_load_date FROM flatbook_date_pricings)
),

available_units as (
  SELECT
      c.name as city,
      b.internal_ref,
      u.br_count,
      u.city_id,
      u.building_id,
      p.unit_id,
      p.target_date,
      p.price
  FROM rm_platform.unit_occupancy_calendar o
  JOIN current_price p ON o.unit_id = p.unit_id
        and o.target_date = p.target_date
  JOIN flatbook.units u ON p.unit_id = u.id
  JOIN flatbook.buildings b ON u.building_id = b.id
  JOIN flatbook.cities c ON b.city_id = c.id
  WHERE o.data_freshness = (SELECT freshness FROM unit_occ_cal_max_fresh)
      and u.load_date = (SELECT max_load_date FROM flatbook_units)
      and b.load_date = (SELECT max_load_date FROM flatbook_buildings)
      and c.load_date = (SELECT max_load_date FROM flatbook_cities)
      and o.occupancy_t_0 = 0
      and o.availability_t_0 = 1
      and o.target_date <= '2020-12-31'
      and o.target_date < u.availability_end_dt
      and u.life_status in ('complete','on_boarding')
      and u.bookable_at is not null
      and u.corporate_sales_booking = false
      and c.id not in (SELECT city_id FROM city_filter_set)
)

SELECT
  a.unit_id,
  a.target_date::date as target_date,
  p.bookable_days_t1,
  round((case when round((a.price * (1+p.price_change))::numeric,0)<=(0.7*a.price) then 0.7*a.price
              when round((a.price * (1+p.price_change))::numeric,0)>=(1.3*a.price) then 1.3*a.price
              else round((a.price * (1+p.price_change))::numeric,0) end)::numeric,0) as price,
  round(a.price::numeric,0) as from_price,
  a.city_id,
  a.building_id,
  a.br_count,
  a.internal_ref,
  current_date as load_date
FROM available_units a
JOIN price_overview p ON a.target_date = p.target_date and a.internal_ref = p.internal_ref and a.br_count = p.br_count
WHERE p.target_date <= '2020-12-31'
  and a.price > 0
