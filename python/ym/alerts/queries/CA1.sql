--This table is so much better. I can solve this in a single, short query.

select
  target_date
  ,u.building_id
  ,u.building_ref as building_ref_adj
  ,u.bedroom_count as br_count
  ,u.neighborhood
  ,neighborhood_id
  ,u.city
  ,u.city_id
  ,dba,
  sum(occupancy_t_0) as total_occupancy_t_0,
  sum(availability_t_0) as total_availability_t_0,
  sum(occupancy_t_1) as total_occupancy_t_1,
  sum(availability_t_1) as total_availability_t_1,
  count(unit_id) as unit_count,
  sum(occupancy_t_0 - occupancy_t_1) as pickup_t_1
from {{ rmp_db }}.rm_platform.unit_occupancy_calendar
  join {{ prod_repl_db }}.core_data_models.dim_unit u on unit_id = u.id
where 1=1
  and u.city = '{{ city_name }}'
  and dba > 7
  and data_freshness = ( select max(data_freshness) as data_freshness from {{ rmp_db }}.rm_platform.unit_occupancy_calendar )
group by
  target_date
  ,u.building_id
  ,u.building_ref
  ,u.bedroom_count
  ,u.neighborhood
  ,neighborhood_id
  ,u.city
  ,u.city_id,
  dba
having total_availability_t_0 > 3
  and total_availability_t_1 > 3
  and pickup_t_1 > 1
order by pickup_t_1 desc, target_date, building_id, br_count
limit {{ ca1_limit }}
