WITH uoc_freshness as (
SELECT max(data_freshness) as freshness FROM rm_platform.unit_occupancy_calendar
),

flatbook_buildings as (
SELECT max(load_date) as max_load_date FROM flatbook.buildings
),

flatbook_cities as (
SELECT max(load_date) as max_load_date FROM flatbook.cities
),

flatbook_units as (
SELECT max(load_date) as max_load_date FROM flatbook.units
),

flatbook_date_pricings as (
SELECT max(load_date) as max_load_date FROM flatbook.date_pricings
),

price_reduction as (
SELECT max(load_date) as max_load_date FROM rm_platform.price_reduction_1
),

uoc_dataset as (
SELECT uoc.*
FROM rm_platform.unit_occupancy_calendar uoc
WHERE 1=1
  and uoc.data_freshness = (SELECT freshness FROM uoc_freshness)
  and uoc.data_freshness >= current_date - 1
  and uoc.br_count in (0,1,2,3,4,5)
  and uoc.target_date <= (current_date + interval '90 day')::date
),

aggregation_table as (
    SELECT
        u.data_freshness::date as snapshot_date,
        u.target_date,
        u.dba,
        u.city,
        u.city_id,
        b.internal_ref as internal_ref,
        u.br_count,
        concat(b.id, u.br_count) as segment_code,
        count(u.unit_id) as unit_count,
        sum(u.occupancy_t_0) as total_occupancy_t_0,
        sum(u.availability_t_0) as total_availability_t_0,
        sum(u.occupancy_t_1) as total_occupancy_t_1,
        sum(u.availability_t_1) as total_availability_t_1
    FROM uoc_dataset u
    JOIN flatbook.buildings b ON u.building_id = b.id
        and b.load_date = (select max_load_date from flatbook_buildings)
    WHERE 1=1
    GROUP BY 6, 2, 3, 5, 4, 7, 1, 8
),

occ_pickup as (
    SELECT
        snapshot_date,
        target_date,
        dba,
        internal_ref,
        unit_count,
        city,
        city_id,
        br_count,
        total_availability_t_0 as t_0_availability,
        round((case when total_availability_t_0 > 0 then total_occupancy_t_0 / total_availability_t_0 else 0 end),2) as t_0,
        round((case when total_availability_t_1 > 0 then total_occupancy_t_1 / total_availability_t_1 else 0 end),2) as t_1
    FROM aggregation_table
    WHERE 1=1
        and target_date <= (current_date + interval '90 day')::date
        and br_count in (0,1,2,3,4,5)
        and segment_code not in
    (
    SELECT item_id
    FROM rm_platform.rmp_item_list
    WHERE notes like '%price_reduction%' and item_grain = 'SEGMENT'
    ) -- segments removed from automation https://app.asana.com/0/1194747733560740/1199077746987565/f
),

pickup_overview as (
  SELECT
    p.target_date,
    p.snapshot_date,
    p.dba,
    p.city,
    p.city_id,
    p.internal_ref,
    p.unit_count,
    p.br_count,
    p.t_0 as occ,
    (p.t_0 - p.t_1) as t1_pickup
  FROM occ_pickup p
),

factorized as (
  SELECT p.target_date,
    p.snapshot_date,
    p.dba,
    p.city,
    p.internal_ref,
    p.unit_count,
    p.br_count,
    p.occ,
    p.t1_pickup,
    o.price_factor
  FROM pickup_overview p
  JOIN rm_platform.occupancy_multiplier o on p.city_id = o.city_id
  WHERE 1=1
       and p.occ >= o.or_lower
       and p.occ <= o.or_upper
       and p.unit_count >= o.segment_size_lower
       and p.unit_count <= o.segment_size_upper
),

price_overview as (
  SELECT
    f.target_date,
    f.snapshot_date,
    f.dba,
    f.city,
    f.internal_ref,
    f.br_count,
    v.segment_size_lower,
    f.unit_count::numeric as unit_count,
    f.t1_pickup::numeric as t1_pickup,
    v.pickup_lower::numeric as pickup_lower,
    v.pickup_upper::numeric as pickup_upper,
    v.price_change_upper::numeric as price_change_upper,
    v.price_change_lower::numeric as price_change_lower,
    f.occ::numeric as occ,
    f.price_factor::numeric as price_factor,    
    round((v.price_change_lower + (v.price_change_upper - v.price_change_lower)/(v.pickup_upper - v.pickup_lower)*(f.t1_pickup-v.pickup_lower))*f.price_factor,4)::numeric as price_change
  FROM factorized f
  JOIN rm_platform.price_velocity_automation v ON f.city = v.city
  WHERE 1=1
      and f.unit_count >= v.segment_size_lower
      and f.unit_count <= v.segment_size_upper
      and f.dba >= v.dba_lower
      and f.dba <= v.dba_upper
      and f.t1_pickup >= v.pickup_lower
      and f.t1_pickup < v.pickup_upper
),

current_price as (
  SELECT
    dp.unit_id,
    dp.price_dt as target_date,
    dp.price
  FROM flatbook.date_pricings dp
  WHERE dp.load_date = (SELECT max_load_date FROM flatbook_date_pricings)
),

available_units as (
  SELECT
      c.name as city,
      b.internal_ref as bldg_internal_ref,
      u.br_count,
      u.city_id,
      u.building_id,
      u.internal_ref as unit_internal_ref,
      p.unit_id,
      p.target_date,
      p.price
  FROM rm_platform.unit_occupancy_calendar o
  JOIN current_price p ON o.unit_id = p.unit_id
        and o.target_date = p.target_date
  JOIN flatbook.units u ON o.unit_id = u.id
  JOIN flatbook.buildings b ON u.building_id = b.id
  JOIN flatbook.cities c ON b.city_id = c.id
  WHERE 1=1
      and o.data_freshness = (SELECT freshness FROM uoc_freshness)
      and u.load_date = (SELECT max_load_date FROM flatbook_units)
      and b.load_date = (SELECT max_load_date FROM flatbook_buildings)
      and c.load_date = (SELECT max_load_date FROM flatbook_cities)
      and o.occupancy_t_0 = 0
      and o.availability_t_0 = 1
      and o.target_date <= (current_date + interval '90 day')::date
      and o.target_date < u.availability_end_dt
      and u.life_status in ('complete','on_boarding')
      and u.bookable_at is not null
      and u.corporate_sales_booking = false
),

latest_records_price_redcn as
(
    SELECT
      p.unit_id,
      p.target_date,
      p.price,
      p.from_price,
      p.city_id,
      p.building_id,
      p.br_count,
      a.bldg_internal_ref,
      a.unit_internal_ref,
      p.load_date
    FROM rm_platform.price_reduction_1 p
    LEFT JOIN available_units a ON p.unit_id = a.unit_id and p.target_date = a.target_date
    WHERE p.load_date = (SELECT max_load_date FROM price_reduction)
)

SELECT
  pr.unit_id,
  pr.target_date,
  pr.price,
  pr.from_price,
  pr.city_id,
  pr.building_id,
  pr.br_count,
  pr.load_date,
  coalesce(po.unit_count,-999999.999) as unit_count,
  coalesce(po.t1_pickup,-999999.999) as t1_pickup,
  coalesce(po.pickup_lower,-999999.999) as pickup_lower,
  coalesce(po.pickup_upper,-999999.999) as pickup_upper,
  coalesce(po.price_change_upper,-999999.999) as price_change_upper,
  coalesce(po.price_change_lower,-999999.999) as price_change_lower,
  coalesce(po.occ,-999999.999) as occ,
  coalesce(po.price_factor,-999999.999) as price_factor,    
  coalesce(po.price_change,-999999.999) as price_change  
FROM latest_records_price_redcn pr
LEFT JOIN price_overview po ON pr.target_date = po.target_date and pr.bldg_internal_ref = po.internal_ref and pr.br_count = po.br_count
