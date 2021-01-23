with neighborhood_occ as (
  select
    date_trunc('week',e.date) as n_dt,
    u.city,
    u.neighborhood,
    u.bedroom_count as br_count,
    count(distinct u.id) as n_cnt,
    sum(case when e.date_status_derived in ('st_booked') then 1.0 end)
        / sum(case when e.date_status_derived in ('st_booked','available_days') then 1.0 end)
        as neighborhood_occupancy
  from {{ prod_repl_db }}.core_data_models.agg_unit_economics_daily e
  left join {{ prod_repl_db }}.core_data_models.dim_unit u on u.id=e.unit_id
  where u.life_status = 'complete'
    and u.corporate_sales_booking = FALSE
    and date_trunc('week',e.date) > current_date
  group by
    n_dt,
    u.city,
    u.neighborhood,
    bedroom_count
  having n_cnt>20 and neighborhood_occupancy is not null
)

, segment_occ as (
  select
   date_trunc('week',e.date) as dt,
   u.building_ref as building_ref_adj,
   u.neighborhood,
   u.bedroom_count as br_count,
   n.neighborhood_occupancy,
   n.n_cnt,
   u.city,

   count(distinct u.id) as cnt,
    sum(case when e.date_status_derived in ('st_booked') then 1.0 end)
        / sum(case when e.date_status_derived in ('st_booked','available_days') then 1.0 end) as segment_occupancy

  from {{ prod_repl_db }}.core_data_models.agg_unit_economics_daily e
  left join {{ prod_repl_db }}.core_data_models.dim_unit u on u.id=e.unit_id
  left join neighborhood_occ n on (
      date_trunc('week',e.date)=n.n_dt
      and u.neighborhood=n.neighborhood
      and u.bedroom_count=n.br_count
      and u.city=n.city
    )
  where u.life_status = 'complete'
   and u.corporate_sales_booking = FALSE
   and date_trunc('week',e.date) > current_date
  group by
   dt,
   building_ref_adj,
   u.neighborhood,
   u.bedroom_count,
   n.neighborhood_occupancy,
   n.n_cnt,
   u.city
  having cnt > 10 and segment_occupancy is not null
)

select
 to_varchar(dt,'yyyy-mm-dd') as target_date,
 datediff('day', current_date, target_Date) as dba,
 building_ref_adj,
 br_count,
 neighborhood,
 city,
 segment_occupancy,
 neighborhood_occupancy,
 cnt as unit_count_segment,
 n_cnt as unit_count_neighborhood
from segment_occ
where abs(segment_occupancy - neighborhood_occupancy) >= 0.1
    and city = '{{ city_name }}'
    and n_cnt - cnt >= 10
order by building_ref_adj, br_count, target_date