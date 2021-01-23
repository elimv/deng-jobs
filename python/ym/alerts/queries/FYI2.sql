---much of this query is old now;
---is the neib filter doing what it's supposed to?

with cancels as (
select
    I.unit_id
    ,I.id as inquiry_id
    ,Dt.dt
    ,UD.internal_ref
    ,UD.building_id
    ,UD.neighborhood_id
    ,UD.neighborhood
    ,UD.br_count
    ,datediff('day', I.cancelled_date, CURRENT_DATE) as days_since_cancelled
from {{ prod_repl_db }}.dashboards.inquiries_derived I
join {{ rmp_db }}.rm_platform.active_units UD on I.unit_id = UD.unit_id
right join {{ dwh_db }}.utils.dates Dt on (Dt.DT >= I.check_in_dt and DT.dt < I.check_out_dt)
where 1=1
    AND datediff('day', I.check_in_dt, CURRENT_DATE) <= {{ horizon }}
    AND cancelled_date is not NULL
    AND booked_at is not NULL
    AND I.check_in_dt > CURRENT_DATE
    AND UD.city ilike '{{ city_name }}'
    --AND days_since_cancelled <= 10
    AND days_since_cancelled <= 1
)

, byBuilding as(
select
  building_id
  ,target_date
  ,br_count
  ,sum(unit_availability-unit_occupancy) as units_unbook_building
  ,sum((unit_availability-unit_occupancy) * unit_price) as sum_unbook_prices_building
  ,sum(unit_availability) as units_in_building
  ,sum(unit_price*unit_availability) as sum_prices_building
  ,max(unit_price*unit_availability) as max_prices_building
from {{ rmp_db }}.rm_platform.aggregated_comp_set_per_unit
where target_date > current_date
  AND distance_miles = {{ comparables_distance }}
  AND city ilike '{{ city_name }}'
group by
  building_id
  ,target_date
  ,br_count
)

, byNeighborhood as(
select
  neighborhood_id
  ,target_date
  ,br_count
  ,sum(unit_availability-unit_occupancy) as units_unbook_neib
  ,sum((unit_availability-unit_occupancy) * unit_price) as sum_unbook_prices_neib
  ,sum(unit_availability) as units_in_neib
  ,sum(unit_price) as sum_prices_neib
from {{ rmp_db }}.rm_platform.aggregated_comp_set_per_unit
where target_date > current_date
  and distance_miles = {{ comparables_distance }}
  and city ilike '{{ city_name }}'
group by
  neighborhood_id
  ,target_date
  ,br_count
)

, byCompSet as(
select
  neighborhood_id
  ,target_date
  ,unit_count as comp_count
  ,br_count
  ,CASE WHEN SONDER_AS_ADR > 0 THEN sonder_As_ADR
        WHEN Sonder_adr > 0 THEN sonder_ADR
        ELSE COALESCE( available_adr, average_daily_rate )
    END as compset_adr
from {{ rmp_db }}.rm_platform.aggregated_comp_set
where target_date > current_date
  AND distance_miles = {{ comparables_distance }}
  AND city ilike '{{ city_name }}'
)

select
    C.*
    ,dp.price as price_current
    ,datediff('day', current_date, C.dt) as dba

    ,B.units_unbook_building
    ,B.units_in_building
    ,CASE WHEN B.units_unbook_building > 1
       THEN (B.sum_unbook_prices_building / B.units_unbook_building)
       ELSE NULL END as adr_build_unbook
    ,CASE WHEN B.units_in_building > 1
       --THEN  (B.sum_prices_building / B.units_in_building)
       THEN  B.max_prices_building
       ELSE NULL END as adr_build_all

    ,N.units_unbook_neib
    ,N.units_in_neib
    ,CASE WHEN N.units_unbook_neib > 1 THEN (N.sum_unbook_prices_neib / N.units_unbook_neib)
      ELSE NULL END as adr_neib_unbook
    ,CASE WHEN N.units_in_neib > 1
       THEN(N.sum_prices_neib / N.units_in_neib)
       ELSE NULL END as adr_neib_all

    ,comp.comp_count as units_in_comp
    ,comp.compset_adr

from cancels as C
     join byBuilding as B on
        (C.building_id = B.building_id
         and C.dt = B.target_date
         and C.br_count = B.br_count)
     join byNeighborhood as N on
        (C.neighborhood_id = N.neighborhood_id
         and C.dt = N.target_date
         and C.br_count = N.br_count)
     join byCompset as Comp on
        (C.neighborhood_id = Comp.neighborhood_id
         and C.dt = Comp.target_date
         and C.br_count = Comp.br_count)
    join {{ prod_repl_db }}.flatbook.date_pricings dp
        on (C.UNIT_ID = dp.unit_id and C.DT = price_dt)
order by C.dt, C.unit_id