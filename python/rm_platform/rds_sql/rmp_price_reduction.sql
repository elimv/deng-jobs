with aggregation_table as (
  select
    u.data_freshness::date as snapshot_date,
    u.target_date,
    u.dba,
    u.city,
    u.city_id,
    b.internal_ref as internal_ref,
    u.br_count,
    count(u.unit_id) as unit_count,
    sum(u.occupancy_t_0) as total_occupancy_t_0,
    sum(u.availability_t_0) as total_availability_t_0,
    sum(u.occupancy_t_1) as total_occupancy_t_1,
    sum(u.availability_t_1) as total_availability_t_1
  from rm_platform.unit_occupancy_calendar u
      join flatbook.buildings b on u.building_id = b.id
  where 1=1
    and b.load_date = (select max(load_date) from flatbook.buildings)
    and u.data_freshness = (select max(data_freshness) as freshness from rm_platform.unit_occupancy_calendar)
    and u.target_date <= '2020-10-31'
    and u.br_count in (0,1,2,3,4,5)
    and u.data_freshness >= current_date - 1
  group by 1,2,3,4,5,6,7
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
    round((case when total_availability_t_0 > 0 then total_occupancy_t_0::real / total_availability_t_0 else 0 end)::numeric,4)*100 as t_0,
    round((case when total_availability_t_1 > 0 then total_occupancy_t_1::real / total_availability_t_1 else 0 end)::numeric,4)*100 as t_1
from aggregation_table
where target_date <= '2020-10-31'
  and br_count in (0,1,2,3,4,5)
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
       and (p.occ >= (o.or_lower*100) and p.occ < (o.or_upper*100))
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
      and f.unit_count >= v.segment_size_lower
      and f.unit_count <= v.segment_size_upper
      and f.dba >= v.dba_lower
      and f.dba <= v.dba_upper
      and f.t1_pickup>= v.pickup_lower
      and f.t1_pickup <= v.pickup_upper
),

current_price as (
  select
    dp.unit_id,
    dp.price_dt as target_date,
    dp.price
  from flatbook.date_pricings dp
    join (select
            p.unit_id,
            p.price_dt as target_date,
            max(p.created_at) as last_updated
          from flatbook.date_pricings p
          where p.load_date = (select max(load_date) from flatbook.date_pricings)
          group by 1,2) l on dp.unit_id = l.unit_id and dp.price_dt = l.target_date and dp.created_at = l.last_updated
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
  where o.data_freshness = (select max(data_freshness) from rm_platform.unit_occupancy_calendar)
      and u.load_date = (select max(load_date) from flatbook.units)
      and b.load_date = (select max(load_date) from flatbook.buildings)
      and c.load_date = (select max(load_date) from flatbook.cities)
      and o.occupancy_t_0 = 0
      and o.availability_t_0 = 1
      and o.target_date <= '2020-10-31'
      and o.target_date < u.availability_end_dt
      and u.life_status in ('complete','on_boarding')
      and u.bookable_at is not null
      and u.corporate_sales_booking = false
),

prices as
(
select
  a.unit_id,
  a.target_date::date as target_date,
  (case when round((a.price * (1+p.price_change))::numeric,0)<=(0.8*a.price) then 0.8*a.price else round((a.price * (1+p.price_change))::numeric,0) end) as price,
  a.city_id,
  a.building_id,
  a.br_count,
  a.internal_ref
from available_units a
   join price_overview p on a.target_date = p.target_date and a.internal_ref = p.internal_ref and a.br_count = p.br_count
where p.target_date <= '2020-10-31'
  and a.price > 0
 )
 
select
  p.unit_id,
  p.target_date,
  (case when c.price_min is not null and p.price < c.price_min then c.price_min when c.price_min is not null and p.price >= c.price_min then p.price when c.price_min is null then p.price end) as price,
  p.city_id,
  p.building_id,
  p.br_count,
  current_date as load_date
from prices p
left join rm_platform.comp_price_ratio_automation c on p.internal_ref = c.building_internal_ref and p.br_count = c.br_count
