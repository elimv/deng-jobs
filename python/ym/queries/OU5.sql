--Redo on OU5 query to use correct comps w/o double counting

--Start by computing Sonder units and their metrics
with sonder_units as(
select
   u.id as unit_id
  ,ud.building_ref_adj
  ,u.building_id
  ,ud.neighborhood
  ,u.neighborhood_id
  ,u.br_count
  ,u.bookable_at
from {{ prod_repl_db }}.flatbook.units u
join {{ prod_repl_db }}.dashboards.units_derived ud using(id)
where ud.unit_id in {{ sonder_units }}
)

, sonder_agg as (
  select
    target_date,
    building_ref_adj,
    building_id,
    neighborhood,
    neighborhood_id ,
    br_count,
    sum(availability_t_0*occupancy_t_0*price) as sum_price_occupied,
    sum(availability_t_0*(1-occupancy_t_0)*price) as sum_price_available,
    sum(occupancy_t_0) as total_occupancy_t_0,
    sum(availability_t_0) as total_availability_t_0
from {{ rmp_db }}.rm_platform.unit_occupancy_calendar uoc
  inner join sonder_units su using(unit_id)
  join {{ prod_repl_db }}.flatbook.date_pricings dp
  on uoc.unit_id = dp.unit_id and uoc.target_date = dp.price_dt
where 1=1
  and target_date >= dateadd('day', 6, current_date)
  and target_date <= dateadd('day', 400, current_date)
  and datediff('day', bookable_at, target_date) >= 30
  and data_freshness = ( select max(data_freshness) as data_freshness from {{ rmp_db }}.rm_platform.unit_occupancy_calendar )
group by
    target_date,
    building_ref_adj,
    building_id,
    neighborhood,
    neighborhood_id ,
    br_count
having total_availability_t_0 >= 5
order by building_ref_adj, target_date
)


--Aggregates relevant Sonder data
, sonder_metrics as (
  select
    target_date,
    building_ref_adj,
    building_id,
    neighborhood,
    neighborhood_id ,
    br_count,
    case when total_availability_t_0 > 0 then total_occupancy_t_0::real / total_availability_t_0 else 0 end as sonder_or,
    case when total_occupancy_t_0 > 0 then sum_price_occupied/total_occupancy_t_0 else 0 end as sonder_adr,
    case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end as sonder_unbooked_adr,
    total_occupancy_t_0 AS sonder_booked_count,
    total_availability_t_0-total_occupancy_t_0 AS sonder_unbooked_count,
    total_availability_t_0 as sonder_unit_count
  from sonder_agg
  order by building_ref_adj, br_count, target_date
)

--Set of all comps and distances from sonder unit
, comp_set_raw as (
  select
  	*
    ,(distance_meters * 0.000621371) as distance_miles
    ,row_number() over (partition by sonder_ucid order by sonder_ucid) as rcnt
  from
  	{{ rmp_db }}.rm_platform.competitive_set
    inner join sonder_units using( unit_id )
)

--Bin comps into ideal distances
, comp_dist_filter as (
  select
    building_ref_adj
    ,br_count
    ,sum( case when distance_miles <= 1 then 1 else 0 end) as comps_1miles
    ,sum( case when distance_miles <= 3 then 1 else 0 end) as comps_3miles
    ,sum( case when distance_miles <= 1000 then 1 else 0 end) as comps_1Kmiles
  from comp_set_raw
  where 1=1
    and rcnt=1
  group by
    building_ref_adj
    ,br_count
)

--Find radius that gives >=5 comps per building
, comp_radius as (
  select
    building_ref_adj
    ,br_count
    ,CASE
      WHEN comps_1miles >= 5 THEN 1
      WHEN comps_3miles >= 5 THEN 3
      ELSE 1000
     END AS use_comp_radius
  from comp_dist_filter
)

--List of comps relevant to each building
, comp_set as (
  select distinct
  c.building_ref_adj
  ,c.br_count
  ,c.sonder_ucid
  --,case when use_comp_radius >= distance_miles then TRUE else FALSE end as comp_is_nearby
  from comp_set_raw c
  join comp_radius rad using(building_ref_adj, br_count)
  where (case when use_comp_radius >= distance_miles then TRUE else FALSE end)
  order by
    building_ref_adj
    ,sonder_ucid
    ,br_count
    --and rcnt = 1  --I use select distinct instead b/c two buildings may share a comp
)

--Comp. Calendar, but by comp instead of by sonder unit
, competitive_calendar_by_comp as (
  select distinct
    sonder_ucid
    ,target_date
    ,is_occupied
    ,is_available
    ,price
  from {{ rmp_db }}.rm_platform.competitive_calendars cc
  join sonder_units su on (cc.unit_id = su.unit_id)
  where 1=1
    --and snapshot_date >= dateadd('day', -1, current_date)
    and target_date >= dateadd('day', 6, current_date)
    and target_date <= dateadd('day', 400, current_date)
    and datediff('day', su.bookable_at, target_date) >= 30
  order by sonder_ucid, target_date
)

--Finally agg the comps
, comp_set_agg as (
  select
    target_date,
    cs.building_ref_adj,
    cs.br_count,
    sum(case when is_occupied = 1 then price else 0 end) as sum_booked_price,
    sum(case when is_occupied = 1 then 1 else 0 end) as count_booked_units,
    sum(case when ((is_occupied = 0) and (is_available = 1)) then price else 0 end) as sum_unbooked_price,
    sum(case when ((is_occupied = 0) and (is_available = 1)) then 1 else 0 end) as count_unbooked_units,
    sum(is_available) as sum_is_available
  from comp_set cs
    join competitive_calendar_by_comp cc using(sonder_ucid)
  group by
     target_date,
     cs.building_ref_adj,
     cs.br_count
)

--And agg by building comps to the metrics
, comp_metrics as (
  select
    target_date
    ,building_ref_adj
    ,br_count
    ,case when count_booked_units >= 1 then (sum_booked_price / count_booked_units) else null end as adr_comps_booked
    ,case when count_unbooked_units >= 1 then (sum_unbooked_price / count_unbooked_units) else null end as adr_comps_unbooked
    ,case when sum_is_available >= 1 then ( count_booked_units / sum_is_available ) else null end as or_comps
    ,sum_is_available as comps_count
    ,count_unbooked_units as comps_unbooked_count
  from comp_set_agg
)

--The final query
select
    sm.building_ref_adj
    ,sm.building_id
    ,neighborhood
    ,neighborhood_id
    ,sm.br_count
    ,datediff('day', current_date, sm.target_date) as dba
    ,sm.target_date
    ,sm.sonder_unbooked_adr
    ,sm.sonder_or
    ,sm.sonder_unit_count as unit_count_segment
    ,cm.adr_comps_unbooked
    ,cm.or_comps
    ,cm.comps_count as number_comparables
from sonder_metrics sm
  join comp_metrics cm using(target_date, building_ref_adj, br_count)
where 1=1
  and dba < 399
  and dba > {{ dba_cutoff }}
  and (sm.sonder_booked_count + sm.sonder_unbooked_count) >= 10
  and (sm.sonder_unbooked_count >= 1)
  and or_comps >= 0.08
order by
  building_ref_adj,
  br_count,
  target_date