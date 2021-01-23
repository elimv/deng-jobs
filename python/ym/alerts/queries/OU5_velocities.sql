--Referencing Sonder units

with sonder_units as (
select
  ID as unit_id
  ,building_ref as building_ref_adj
  ,bedroom_count as br_count
  ,bookable_at
from {{ prod_repl_db }}.core_data_models.dim_unit
where unit_id in {{ sonder_units }}
)


--Essentially copied from occupancy_rate.sql (which powers RMP)
, aggregation_table as (
select
    target_date,
    dba,
    building_ref_adj,
    br_count,
    sum(occupancy_t_0) as total_occupancy_t_0,
    sum(availability_t_0) as total_availability_t_0,
    sum(occupancy_t_1) as total_occupancy_t_1,
    sum(availability_t_1) as total_availability_t_1,
    sum(occupancy_t_2) as total_occupancy_t_2,
    sum(availability_t_2) as total_availability_t_2,
    sum(occupancy_t_3) as total_occupancy_t_3,
    sum(availability_t_3) as total_availability_t_3,
    sum(occupancy_t_7) as total_occupancy_t_7,
    sum(availability_t_7) as total_availability_t_7,
    sum(occupancy_t_14) as total_occupancy_t_14,
    sum(availability_t_14) as total_availability_t_14,
    --listagg(unit_id,';') as unit_list,
    count(unit_id) as unit_count
from {{ rmp_db }}.rm_platform.unit_occupancy_calendar
  join sonder_units using(unit_id)
where 1=1
    and dba > {{ dba_cutoff }}
    and dba < 400
    and datediff('day', bookable_at, target_date) >= 30
group by
    target_date,
    dba,
    building_ref_adj,
    br_count
)

select
  target_date,
  dba,
  building_ref_adj,
  br_count,
  unit_count,
  case when total_availability_t_0 > 0 then total_occupancy_t_0::real / total_availability_t_0
    else 0 end as occupancy_rate_t_0,
  case when total_availability_t_1 > 0 then total_occupancy_t_1::real / total_availability_t_1
    else 0 end as occupancy_rate_t_1,
  case when total_availability_t_2 > 0 then total_occupancy_t_2::real / total_availability_t_2
    else 0 end as occupancy_rate_t_2,
  case when total_availability_t_3 > 0 then total_occupancy_t_3::real / total_availability_t_3
    else 0 end as occupancy_rate_t_3,
  case when total_availability_t_7 > 0 then total_occupancy_t_7::real / total_availability_t_7
    else 0 end as occupancy_rate_t_7,
  case when total_availability_t_14 > 0 then total_occupancy_t_14::real / total_availability_t_14
    else 0 end as occupancy_rate_t_14
  from aggregation_table
 order by target_date asc