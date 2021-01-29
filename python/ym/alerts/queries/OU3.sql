with preOR as (
select
  target_date
  ,ud.building_id
  ,UD.building_ref as building_ref_adj
  ,UD.bedroom_count as br_count
  ,UD.neighborhood ,neighborhood_id
  ,UD.city
  ,ud.city_id
  ,dba ,
  sum(occupancy_t_0) as total_occupancy_t_0,
  sum(availability_t_0) as total_availability_t_0
  --count(unit_id) as unit_count,
  --sum(occupancy_t_0 - occupancy_t_1) as pickup_t_1
from {{ rmp_db }}.rm_platform.unit_occupancy_calendar
  join {{ prod_repl_db }}.core_data_models.dim_unit UD on unit_id = UD.ID
where 1=1
  and UD.city = '{{ city_name }}'
  and datediff('day', bookable_at, target_date) >= 90
  and dba <= 140
  and data_freshness = ( select max(data_freshness) as data_freshness from {{ rmp_db }}.rm_platform.unit_occupancy_calendar )
-- decided not to do Rampup cutoff? (it's there, bookable_at?)
group by
  target_date
  ,ud.building_id
  ,UD.building_ref
  ,UD.bedroom_count
  ,UD.neighborhood ,neighborhood_id
  ,UD.city
  ,ud.city_id,
  dba
having total_availability_t_0 > 10
)


select
  target_date
  ,building_id
  ,building_ref_adj
  ,br_count
  ,neighborhood
  ,neighborhood_id
  ,city
  ,city_id
  ,dba
  ,total_occupancy_t_0
  ,total_availability_t_0
  ,(total_occupancy_t_0 / total_availability_t_0) as occ_rate
from preOR as P
order by building_id, br_count, dba asc