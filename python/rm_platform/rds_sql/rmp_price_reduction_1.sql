with uoc_freshness as (
  select max(data_freshness) as freshness from rm_platform.unit_occupancy_calendar
),

building_load_date as (
  select max(load_date) as freshness from flatbook.buildings
),

uoc_dataset as (
  select uoc.*
  from rm_platform.unit_occupancy_calendar uoc
  where 1=1
    and uoc.data_freshness = (select freshness from uoc_freshness)
    and uoc.data_freshness >= current_date - 1
    and uoc.br_count in (0,1,2,3,4,5)
    and uoc.target_date <= (current_date + interval '90 day')::date
),

aggregation_table as (
  select
    u.data_freshness::date as snapshot_date,
    u.target_date,
    u.dba,
    u.city,
    u.city_id,
    b.internal_ref as internal_ref,
    concat(b.id, u.br_count) as segment_code,
    u.br_count,
    count(u.unit_id) as unit_count,
    sum(u.occupancy_t_0) as total_occupancy_t_0,
    sum(u.availability_t_0) as total_availability_t_0,
    sum(u.occupancy_t_1) as total_occupancy_t_1,
    sum(u.availability_t_1) as total_availability_t_1
  from uoc_dataset u
      join flatbook.buildings b on u.building_id = b.id
    and b.load_date = (select freshness from building_load_date)
  where 1=1
  group by 6, 2, 3, 5, 4, 7, 1, 8
),

occ_pickup as (
  select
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
  from aggregation_table
  where target_date <= (current_date + interval '90 day')::date
    and br_count in (0,1,2,3,4,5)
    and segment_code not in
    (
    select item_id
    from rm_platform.rmp_item_list
    where notes like '%price_reduction%' and item_grain = 'SEGMENT'
    ) -- segments removed from automation https://app.asana.com/0/1194747733560740/1199077746987565/f
),

pickup_overview as (
  select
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
  from occ_pickup p
),

factorized as (
  select p.target_date,
    p.snapshot_date,
    p.dba,
    p.city,
    p.internal_ref,
    p.unit_count,
    p.br_count,
    p.occ,
    p.t1_pickup,
    o.price_factor
  from pickup_overview p
  join rm_platform.occupancy_multiplier o on p.city_id = o.city_id
  where 1=1
       and p.occ >= o.or_lower
       and p.occ <= o.or_upper
       and p.unit_count >= o.segment_size_lower
       and p.unit_count <= o.segment_size_upper
),

price_overview as (
  select
    f.target_date,
    f.snapshot_date,
    f.dba,
    f.city,
    f.internal_ref,
    f.br_count,
    v.segment_size_lower,
    f.t1_pickup,
    v.pickup_lower,
    v.pickup_upper,
    v.price_change_upper,
    v.price_change_lower,
    f.occ,
    round((v.price_change_lower + (v.price_change_upper - v.price_change_lower)/(v.pickup_upper - v.pickup_lower)*(f.t1_pickup-v.pickup_lower))*f.price_factor,4) as price_change
  from factorized f
  join rm_platform.price_velocity_automation v on f.city = v.city
  where 1=1
      and f.unit_count >= v.segment_size_lower
      and f.unit_count <= v.segment_size_upper
      and f.dba >= v.dba_lower
      and f.dba <= v.dba_upper
      and f.t1_pickup >= v.pickup_lower
      and f.t1_pickup < v.pickup_upper
),

current_price as (
  select
    dp.unit_id,
    dp.price_dt as target_date,
    dp.price
  from flatbook.date_pricings dp
  where dp.load_date = (select max(load_date) from flatbook.date_pricings)
),

available_units as (
  select
      c.name as city,
      b.internal_ref,
      u.br_count,
      u.city_id,
      u.building_id,
      p.unit_id,
      p.target_date,
      p.price
  from rm_platform.unit_occupancy_calendar o
       join current_price p on o.unit_id = p.unit_id
        and o.target_date = p.target_date
     join flatbook.units u on p.unit_id = u.id
     join flatbook.buildings b on u.building_id = b.id
     join flatbook.cities c on b.city_id = c.id
  where
      o.data_freshness = (select freshness from uoc_freshness)
      and u.load_date = (select max(load_date) from flatbook.units)
      and b.load_date = (select freshness from building_load_date)
      and c.load_date = (select max(load_date) from flatbook.cities)
      and o.occupancy_t_0 = 0
      and o.availability_t_0 = 1
      and o.target_date <= (current_date + interval '90 day')::date
      and o.target_date < u.availability_end_dt
      and u.life_status in ('complete','on_boarding')
      and u.bookable_at is not null
      and u.corporate_sales_booking = false
),

prices as (
select
  a.unit_id,
  a.target_date::date as target_date,
  (case when round((a.price * (1+p.price_change))::numeric,0)<=(0.8*a.price) then 0.8*a.price else round((a.price * (1+p.price_change))::numeric,0) end) as price,
  a.price as from_price,
  a.city_id,
  a.building_id,
  a.br_count,
  a.internal_ref
from available_units a
join price_overview p on a.target_date = p.target_date and a.internal_ref = p.internal_ref and a.br_count = p.br_count
where a.price > 0
)

select
  p.unit_id,
  p.target_date,
  (case when c.price_min is not null and p.price < c.price_min then c.price_min when c.price_min is not null and p.price >= c.price_min then p.price when c.price_min is null then p.price end) as price,
  p.from_price,
  p.city_id,
  p.building_id,
  p.br_count,
  current_date as load_date
from prices p
left join rm_platform.comp_price_ratio_automation c on p.internal_ref = c.building_internal_ref and p.br_count = c.br_count
