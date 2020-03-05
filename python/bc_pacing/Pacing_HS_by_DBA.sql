with pre_pickup as(
SELECT
  target_date, 
  dba,
  UD.br_count,
  UD.city,
  oc.city_id,
  building_id,
  UD.building_ref_adj,
  UD.neighborhood,
  SUM(occupancy_t_0) AS total_occupancy_t_0,
  SUM(availability_t_0) AS total_availability_t_0,
  SUM(occupancy_t_3) AS total_occupancy_t_7,
  SUM(availability_t_3) AS total_availability_t_7,
  COUNT(unit_id) as unit_count
FROM rm_platform.rm_platform.unit_occupancy_calendar oc
join prod_repl.dashboards.units_derived UD on UD.ID = unit_id
WHERE 1=1
  and data_freshness = ( select max(data_freshness) as data_freshness from rm_platform.unit_occupancy_calendar )
GROUP BY 
  target_date, 
  dba,
  UD.br_count,
  UD.city,
  oc.city_id,
  building_id,
  building_ref_adj,
  UD.neighborhood
)

, occ_pickup as (
SELECT
  target_date, 
  dba,
  br_count,
  city,
  city_id,
  building_id,
  building_ref_adj,
  neighborhood,
  unit_count
  ,(CASE WHEN total_availability_t_0 > 0 THEN total_occupancy_t_0::real / total_availability_t_0 ELSE 0 END) 
    - (CASE WHEN total_availability_t_7 > 0 THEN total_occupancy_t_7::real / total_availability_t_7 ELSE 0 END) as t_0_to_t_7_pickup
  , CASE WHEN total_availability_t_0 > 0 THEN total_occupancy_t_0::real / total_availability_t_0 ELSE 0 END as t_0_occupancy
  , CASE WHEN total_availability_t_7 > 0 THEN total_occupancy_t_7::real / total_availability_t_7 ELSE 0 END as t_7_occupancy
FROM pre_pickup AS aggregation_table
where unit_count>10
)

, x as (
select 
  mp.city,
  mp.city_id::int as city_id,
  property_size,
  CASE WHEN property_size = '0' THEN 0
    WHEN property_size = '1' THEN 1
    WHEN property_size = '2' THEN 2
    WHEN property_size = '3' THEN 3
    WHEN property_size = '4+' THEN 4
    ELSE NULL END 
      as br_count,
  mp.target_date,
  mp.snapshot_date,
  booking_pct,
  lag(booking_pct,7) over 
    (order by mp.city_id, mp.property_size, mp.target_date, mp.snapshot_date) as t_7_target
from rm_platform.rm_platform.market_booking_progress mp
where mp.property_size in ('1','2','3')
and datediff('day',current_date,mp.target_date)<120
and datediff('day',current_date,mp.target_date)>0
and datediff('day', mp.snapshot_date, current_date)<15
order by 1,2,3,4,5
)

select 
    x.city,
    x.city_id,
    x.br_count, 
    o.building_id,
    building_ref_adj,
    neighborhood,
    dba,
    to_varchar(x.target_date,'yyyy-mm-dd') as target_date,
    (booking_pct-t_7_target)*occ_rate as expected_pickup,
    t_0_to_t_7_pickup as actual_pickup, 
    o.t_0_occupancy as t0_occupancy,
    o.t_7_occupancy as t7_occupancy,
    o.unit_count,
    round((actual_pickup-expected_pickup)*unit_count) as roomnight_deviation,
    w.weight,
    abs(roomnight_deviation*weight) as score
from x
left join rm_platform.rm_platform.target_occ_rate t on x.target_date=t.target_date and x.city_id=t.city_id and x.property_size=t.property_size
left join occ_pickup o on x.target_date=o.target_date and x.city_id=o.city_id and x.br_count=o.br_count
left join rm_platform.rm_platform.health_score_weights w using (city, property_size, DBA)
where x.snapshot_date = current_date
and actual_pickup is not null
order by 1,3,4,7;