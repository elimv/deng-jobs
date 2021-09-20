{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='as_at_date'
    )
}}

-- CTE to get the snapshot date for previous month
/*
WITH get_month_dates AS (
SELECT DISTINCT d.month_end_date as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
WHERE DATE_TRUNC('month',d.date) = DATEADD('month', -1, DATE_TRUNC('month',current_date()))
)

-- CTE to get the units availability start date
, unit_date_windows AS (
SELECT
units.id AS unit_id
, city
, COALESCE((CONVERT_TIMEZONE('UTC', units.timezone, units.bookable_at::timestamp_ntz)::date),units.availability_start_date) AS first_available_day
, LEAST(CURRENT_DATE(), DATEADD('day', -1, units.approx_dead_date)) AS most_recent_available_day
FROM prod_repl.core_data_models.dim_unit AS units
)

-- CTE to get occupied nights for the city
, occupied_night_cte AS (

SELECT  a.city
, TO_DATE(DATE_TRUNC('month', u.date)) as month_start_date
, last_day(u.date, 'month') as month_end_date
, d.snapshot_date as as_at_date
, count(*) as occupied_nights
FROM prod_repl.cdm_snapshots.dim_unit_calendar_daily_snapshots u
  JOIN get_month_dates d on d.snapshot_date = u.snapshot_date
  JOIN unit_date_windows a on u.unit_id = a.unit_id
    AND d.snapshot_date >= a.first_available_day
WHERE date_status = 'booked'
  AND last_day(u.date, 'month') = d.snapshot_date
GROUP BY  1,2,3,4
)

-- CTE to get checkouts for the city
, checkouts_cte AS (
SELECT city
 , TO_DATE(DATE_TRUNC('month', check_out_dt)) as month_start_date
 , last_day(check_out_dt, 'month') AS month_end_date
 , d.snapshot_date as as_at_date
 , count(distinct inquiry_id) as checkouts
FROM prod_repl.cdm_snapshots.fact_inquiry_snapshots AS i
JOIN get_month_dates AS d ON i.snapshot_date = d.snapshot_date
                   WHERE state_derived = 'booked'
  AND last_day(check_out_dt, 'month') = d.snapshot_date
GROUP BY 1,2,3,4
order by 1 desc ,2 )

-- CTE to get contract units as of snapshot date of month end + 1
, contracted_units_cte AS (
SELECT DISTINCT u.city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
where (d.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
group by u.city, d.snapshot_date
)

-- This CTE is to find all the units with internal_ref same as building_ref and have booking
, valid_units_edge_case as
(
select distinct unit_id
from PROD_REPL.CORE_DATA_MODELS.dim_unit u
right join PROD_REPL.CORE_DATA_MODELS.fact_inquiry_stage fi on fi.unit_id = u.id
  where internal_ref = building_ref
)

-- CTE to get the live units for each month
, live_units_cte AS (

SELECT DISTINCT u.city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as live_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
 WHERE (((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.snapshot_date) AND AVAILABILITY_START_DATE <= d.snapshot_date)
  AND APPROX_DEAD_DATE > d.snapshot_date
  and  (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, d.snapshot_date
)

-- CTE to get contract buildings as of snapshot date of month end + 1

, get_building_details AS (

SELECT DISTINCT u.city
, d.snapshot_date
, u.building_ref
, min(CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) as BOOKABLE_AT
, min(AVAILABILITY_START_DATE) as AVAILABILITY_START_DATE
, min(SIGN_DATE) as SIGN_DATE
, max(APPROX_DEAD_DATE) as APPROX_DEAD_DATE
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
  where (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, d.snapshot_date,building_ref
)
--select * from get_building_details;

, contracted_buildings_cte AS (

SELECT DISTINCT city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref) as contracted_buildings
from get_building_details u
  join get_month_dates d ON u.snapshot_date = d.snapshot_date
  join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
  where (d.snapshot_date between SIGN_DATE and u.bookable_at) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
  group by city
  , d.snapshot_date

)

-- CTE to get live buildings

, live_buildings_cte AS (

SELECT DISTINCT city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref) as live_buildings
from get_building_details u
  join get_month_dates d ON u.snapshot_date = d.snapshot_date
   WHERE ( u.bookable_at < d.snapshot_date AND AVAILABILITY_START_DATE < d.snapshot_date)
  AND APPROX_DEAD_DATE > d.snapshot_date
  group by city
  , d.snapshot_date

),

room_nights_revenue as
(
SELECT du.city
  , DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) AS month_start_date
  , last_day(fia.parent_inquiry_booked_at, 'month') AS month_end_date
  , rev.snapshot_date AS as_at_date
  , SUM(
    CASE WHEN rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner') THEN 1 ELSE 0 END
  ) AS room_nights
  , SUM(
    COALESCE(
      rev.ltr_base, 0
    ) + COALESCE(
      rev.ltr_channel_commission, 0
    ) + COALESCE(
      rev.ltr_cleaning, 0
    ) + COALESCE(
      rev.str_base, 0
    ) + COALESCE(rev.str_channel_commission, 0) + COALESCE(rev.str_cleaning, 0)
  ) AS room_revenue
FROM prod_repl.cdm_snapshots.agg_unit_economics_daily_snapshots AS rev
JOIN get_month_dates d ON d.snapshot_date = rev.snapshot_date
-- get units
LEFT JOIN prod_repl.core_data_models.dim_unit AS du
  ON du.id = rev.unit_id
LEFT JOIN prod_repl.flatbook.units AS u
  ON du.id = u.id
-- get inquiries
LEFT JOIN prod_repl.core_data_models.fact_inquiry AS fi
  ON rev.date_status_id = fi.inquiry_id
AND rev.table_source = fi.table_source
     AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner')
LEFT JOIN prod_repl.core_data_models.fact_inquiry_adjustment AS fia
  ON fi.inquiry_id = fia.inquiry_id
AND rev.table_source = fia.table_source
WHERE 1 = 1
AND fia.parent_inquiry_booked_at >= month_start_date
  AND fia.parent_inquiry_booked_at <= month_end_date
  AND month_end_date = rev.snapshot_date
GROUP BY du.city
        , month_start_date
        , month_end_date
        , as_at_date

  )

SELECT COALESCE(bn.city, ck.city, cu.city, cb.city, lu.city, lb.city, rnr.city) as city
, TO_DATE(COALESCE(bn.month_start_date, ck.month_start_date, cu.month_start_date, cb.month_start_date, lu.month_start_date, lb.month_start_date, rnr.month_start_date)) as month_start_date
, COALESCE(bn.month_end_date, ck.month_end_date, cu.month_end_date, cb.month_end_date, lu.month_end_date, lb.month_end_date, rnr.month_end_date) as month_end_date
, COALESCE(bn.as_at_date, ck.as_at_date, cu.as_at_date, cb.as_at_date, lu.as_at_date, lb.as_at_date, rnr.as_at_date) as as_at_date
, sum(occupied_nights) as occupied_nights
, sum(checkouts) as checkouts
, sum(room_nights) as room_nights
, sum(room_revenue) as room_revenue
, sum(contracted_units) as contracted_units
, sum(live_units) as live_units
, sum(contracted_buildings) as contracted_buildings
, sum(live_buildings) as live_buildings
from occupied_night_cte bn
FULL OUTER JOIN checkouts_cte ck ON bn.city = ck.city
                               AND bn.month_start_date = ck.month_start_date

FULL OUTER JOIN contracted_units_cte cu ON bn.city = cu.city
                               AND bn.month_start_date = cu.month_start_date

FULL OUTER JOIN contracted_buildings_cte cb ON bn.city = cb.city
                               AND bn.month_start_date = cb.month_start_date

FULL OUTER JOIN live_units_cte lu ON bn.city = lu.city
                               AND bn.month_start_date = lu.month_start_date

FULL OUTER JOIN live_buildings_cte lb ON bn.city = lb.city
                               AND bn.month_start_date = lb.month_start_date

FULL OUTER JOIN room_nights_revenue rnr ON bn.city = rnr.city
                               AND bn.month_start_date = rnr.month_start_date
GROUP BY 1,2,3,4

*/
------------------------------------------------- One time update ran using below query ------------------------------------------

-- CTE to get the snapshot date for previous month

WITH get_month_dates AS (
SELECT DISTINCT d.month_end_date as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
WHERE DATE_TRUNC('month',d.date) = DATEADD('month', -1, DATE_TRUNC('month',current_date()))

)

-- CTE to get the units availability start date
, min_snapshot_date AS (
SELECT last_day(MIN(min_date.snapshot_date), 'month') AS snapshot_date
  FROM prod_repl.cdm_snapshots.agg_unit_economics_daily_snapshots as min_date
)

-- CTE to get the units availability start date
, unit_date_windows AS (
SELECT units.id AS unit_id
, city
, COALESCE((CONVERT_TIMEZONE('UTC', units.timezone, units.bookable_at::timestamp_ntz)::date),units.availability_start_date) AS first_available_day
, LEAST(CURRENT_DATE(), DATEADD('day', -1, units.approx_dead_date)) AS most_recent_available_day
FROM prod_repl.core_data_models.dim_unit AS units
)

-- CTE to get occupied nights for the city

, occupied_night_cte AS (

SELECT  a.city
, TO_DATE(DATE_TRUNC('month', u.date)) as month_start_date
, last_day(u.date, 'month') as month_end_date
, d.snapshot_date as as_at_date
, count(*) as occupied_nights
FROM prod_repl.cdm_snapshots.dim_unit_calendar_daily_snapshots u
  JOIN get_month_dates d on d.snapshot_date = u.snapshot_date
  JOIN unit_date_windows a on u.unit_id = a.unit_id
    AND d.snapshot_date >= a.first_available_day
WHERE date_status = 'booked'
  AND last_day(u.date, 'month') = d.snapshot_date
GROUP BY  1,2,3,4

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020
  UNION ALL

SELECT  a.city
, TO_DATE(DATE_TRUNC('month', u.date)) as month_start_date
, last_day(u.date, 'month') as month_end_date
, dm.snapshot_date as as_at_date
, count(*) as occupied_nights
FROM prod_repl.cdm_snapshots.dim_unit_calendar_daily_snapshots u
  JOIN min_snapshot_date dm on dm.snapshot_date = u.snapshot_date
  JOIN unit_date_windows a on u.unit_id = a.unit_id
    AND dm.snapshot_date >= a.first_available_day
WHERE date_status = 'booked'
  AND last_day(u.date, 'month') < dm.snapshot_date
  AND DATE_TRUNC('month', u.date) < '2020-06-01'
GROUP BY  1,2,3,4

)


-- CTE to get checkouts

, checkouts_cte AS (
  SELECT city
 , TO_DATE(DATE_TRUNC('month', check_out_dt)) as month_start_date
 , last_day(check_out_dt, 'month') AS month_end_date
 , d.snapshot_date as as_at_date
 , count(distinct inquiry_id) as checkouts
FROM prod_repl.cdm_snapshots.fact_inquiry_snapshots AS i
JOIN get_month_dates AS d ON i.snapshot_date = d.snapshot_date
                   WHERE state_derived = 'booked'
  AND last_day(check_out_dt, 'month') = d.snapshot_date
GROUP BY 1,2,3,4

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020
  UNION ALL

 SELECT city
 , TO_DATE(DATE_TRUNC('month', i.check_out_dt)) as month_start_date
 , last_day(i.check_out_dt, 'month') AS month_end_date
 , d.snapshot_date as as_at_date
 , count(distinct i.inquiry_id) as checkouts
FROM prod_repl.cdm_snapshots.fact_inquiry_snapshots AS i
JOIN min_snapshot_date AS d ON i.snapshot_date = d.snapshot_date
                   WHERE state_derived = 'booked'
  AND last_day(check_out_dt, 'month') < d.snapshot_date
  AND DATE_TRUNC('month', i.check_out_dt) < '2020-06-01'
GROUP BY 1,2,3,4

 )

-- CTE to get the contracted units for each month
, contracted_units_cte AS (

SELECT DISTINCT u.city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
where (d.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
group by u.city, d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL

  SELECT DISTINCT u.city
, TO_DATE(DATE_TRUNC('month',dm.snapshot_date)) as month_start_date
, dm.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join min_snapshot_date d on d.snapshot_date = u.snapshot_date
join get_month_dates dm
on (dm.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((dm.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (dm.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
  where dm.snapshot_date < '2020-06-30'
group by u.city, dm.snapshot_date, d.snapshot_date

)

-- This CTE is to find all the units with internal_ref same as building_ref and have booking
, valid_units_edge_case as
(
select distinct unit_id
from PROD_REPL.CORE_DATA_MODELS.dim_unit u
right join PROD_REPL.CORE_DATA_MODELS.fact_inquiry_stage fi on fi.unit_id = u.id
  where internal_ref = building_ref
)

-- CTE to get the live units for each month
, live_units_cte AS (

SELECT DISTINCT u.city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as live_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
 WHERE ((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.snapshot_date
        AND AVAILABILITY_START_DATE <= d.snapshot_date)
  AND APPROX_DEAD_DATE > d.snapshot_date
  and  (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL


SELECT DISTINCT u.city
, TO_DATE(DATE_TRUNC('month',dm.snapshot_date)) as month_start_date
, dm.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as live_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join min_snapshot_date d on d.snapshot_date = u.snapshot_date
join get_month_dates dm
 on ((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= dm.snapshot_date
        AND AVAILABILITY_START_DATE <= dm.snapshot_date)
  AND APPROX_DEAD_DATE > dm.snapshot_date
  where dm.snapshot_date < '2020-06-30'
  and (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, dm.snapshot_date, d.snapshot_date

)

-- CTE to get the contracted buildings for each month
, get_building_details AS (

SELECT DISTINCT u.city
, d.snapshot_date
, u.building_ref
, min(CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) as BOOKABLE_AT
, min(AVAILABILITY_START_DATE) as AVAILABILITY_START_DATE
, min(SIGN_DATE) as SIGN_DATE
, max(APPROX_DEAD_DATE) as APPROX_DEAD_DATE
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
where (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, d.snapshot_date,building_ref
)

, contracted_buildings_cte AS (

SELECT DISTINCT city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref ) as contracted_buildings
from get_building_details u
  join get_month_dates d ON u.snapshot_date = d.snapshot_date
  join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
  where (d.snapshot_date between SIGN_DATE and u.bookable_at ) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
  group by city
  , d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL

SELECT DISTINCT city
, TO_DATE(DATE_TRUNC('month',dm.snapshot_date)) as month_start_date
, dm.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref ) as contracted_buildings
from get_building_details u
join min_snapshot_date d ON u.snapshot_date = d.snapshot_date
join get_month_dates dm
on (dm.snapshot_date between SIGN_DATE and  u.bookable_at ) or
((dm.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (dm.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
  where dm.snapshot_date < '2020-06-30'
    group by city
  , dm.snapshot_date
  , d.snapshot_date
)

-- CTE to get live buildings

, live_buildings_cte AS (

SELECT DISTINCT city
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref ) as live_buildings
from get_building_details u
  join get_month_dates d ON u.snapshot_date = d.snapshot_date
   WHERE ( u.bookable_at <= d.snapshot_date
    AND AVAILABILITY_START_DATE <= d.snapshot_date)
  AND APPROX_DEAD_DATE > d.snapshot_date
  group by city
  , d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL

SELECT DISTINCT city
, TO_DATE(DATE_TRUNC('month',dm.snapshot_date)) as month_start_date
, dm.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref ) as contracted_buildings
from get_building_details u
join min_snapshot_date d ON u.snapshot_date = d.snapshot_date
join get_month_dates dm
on ( u.bookable_at <= dm.snapshot_date
    AND AVAILABILITY_START_DATE <= dm.snapshot_date)
  AND APPROX_DEAD_DATE > dm.snapshot_date
  where dm.snapshot_date < '2020-06-30'
    group by city
  , dm.snapshot_date
  , d.snapshot_date

),

room_nights_revenue as
(
SELECT du.city
  , DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) AS month_start_date
  , last_day(fia.parent_inquiry_booked_at, 'month') AS month_end_date
  , rev.snapshot_date AS as_at_date
  , SUM(
    CASE WHEN rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner') THEN 1 ELSE 0 END
  ) AS room_nights
  , SUM(
    COALESCE(
      rev.ltr_base, 0
    ) + COALESCE(
      rev.ltr_channel_commission, 0
    ) + COALESCE(
      rev.ltr_cleaning, 0
    ) + COALESCE(
      rev.str_base, 0
    ) + COALESCE(rev.str_channel_commission, 0) + COALESCE(rev.str_cleaning, 0)
  ) AS room_revenue
FROM prod_repl.cdm_snapshots.agg_unit_economics_daily_snapshots AS rev
JOIN get_month_dates d ON d.snapshot_date = rev.snapshot_date
-- get units
LEFT JOIN prod_repl.core_data_models.dim_unit AS du
  ON du.id = rev.unit_id
LEFT JOIN prod_repl.flatbook.units AS u
  ON du.id = u.id
-- get inquiries
LEFT JOIN prod_repl.core_data_models.fact_inquiry AS fi
  ON rev.date_status_id = fi.inquiry_id
AND rev.table_source = fi.table_source
     AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner')
LEFT JOIN prod_repl.core_data_models.fact_inquiry_adjustment AS fia
  ON fi.inquiry_id = fia.inquiry_id
AND rev.table_source = fia.table_source
WHERE 1 = 1
AND fia.parent_inquiry_booked_at >= month_start_date
  AND fia.parent_inquiry_booked_at <= month_end_date
 -- AND date_trunc('month', fia.parent_inquiry_booked_at::date) >= '2018-01-01'
  AND month_end_date = rev.snapshot_date
GROUP BY du.city
        , month_start_date
        , month_end_date
        , as_at_date

-- We have to add this section to get data before Jun 20. Snapshot table contains data only after Jun 12 2020
-- , so for the periods before June 20, we are using snapshot as of Jun 30, 2020

UNION

SELECT du.city
  , DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) AS month_start_date
  , last_day(fia.parent_inquiry_booked_at, 'month') AS month_end_date
  , rev.snapshot_date AS as_at_date
  , SUM(
    CASE WHEN rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner') THEN 1 ELSE 0 END
  ) AS room_nights
  , SUM(
    COALESCE(
      rev.ltr_base, 0
    ) + COALESCE(
      rev.ltr_channel_commission, 0
    ) + COALESCE(
      rev.ltr_cleaning, 0
    ) + COALESCE(
      rev.str_base, 0
    ) + COALESCE(rev.str_channel_commission, 0) + COALESCE(rev.str_cleaning, 0)
  ) AS room_revenue
FROM prod_repl.cdm_snapshots.agg_unit_economics_daily_snapshots AS rev
JOIN min_snapshot_date d ON d.snapshot_date = rev.snapshot_date
LEFT JOIN prod_repl.core_data_models.dim_unit AS du
  ON du.id = rev.unit_id
LEFT JOIN prod_repl.flatbook.units AS u
  ON du.id = u.id
-- get inquiries
LEFT JOIN prod_repl.core_data_models.fact_inquiry AS fi
  ON rev.date_status_id = fi.inquiry_id
AND rev.table_source = fi.table_source
     AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner')
LEFT JOIN prod_repl.core_data_models.fact_inquiry_adjustment AS fia
  ON fi.inquiry_id = fia.inquiry_id
AND rev.table_source = fia.table_source
WHERE 1 = 1
  AND month_end_date < rev.snapshot_date
 -- and date_trunc('month', fia.parent_inquiry_booked_at::date) >= '2018-01-01'
 and date_trunc('month', fia.parent_inquiry_booked_at::date) < '2020-06-01'
GROUP BY du.city
        , month_start_date
        , month_end_date
        , as_at_date
  )
--select * from contracted_buildings_cte

SELECT COALESCE(bn.city, ck.city, cu.city, cb.city, lu.city, lb.city, rnr.city) as city
, TO_DATE(COALESCE(bn.month_start_date, ck.month_start_date, cu.month_start_date, cb.month_start_date, lu.month_start_date, lb.month_start_date, rnr.month_start_date)) as month_start_date
, COALESCE(bn.month_end_date, ck.month_end_date, cu.month_end_date, cb.month_end_date, lu.month_end_date, lb.month_end_date, rnr.month_end_date) as month_end_date
, COALESCE(bn.as_at_date, ck.as_at_date, cu.as_at_date, cb.as_at_date, lu.as_at_date, lb.as_at_date, rnr.as_at_date) as as_at_date
, sum(occupied_nights) as occupied_nights
, sum(checkouts) as checkouts
, sum(room_nights) as room_nights
, sum(room_revenue) as room_revenue
, sum(contracted_units) as contracted_units
, sum(live_units) as live_units
, sum(contracted_buildings) as contracted_buildings
, sum(live_buildings) as live_buildings
from occupied_night_cte bn
FULL OUTER JOIN checkouts_cte ck ON bn.city = ck.city
                               AND bn.month_start_date = ck.month_start_date

FULL OUTER JOIN contracted_units_cte cu ON bn.city = cu.city
                               AND bn.month_start_date = cu.month_start_date

FULL OUTER JOIN contracted_buildings_cte cb ON bn.city = cb.city
                               AND bn.month_start_date = cb.month_start_date

FULL OUTER JOIN live_units_cte lu ON bn.city = lu.city
                               AND bn.month_start_date = lu.month_start_date

FULL OUTER JOIN live_buildings_cte lb ON bn.city = lb.city
                               AND bn.month_start_date = lb.month_start_date

FULL OUTER JOIN room_nights_revenue rnr ON bn.city = rnr.city
                               AND bn.month_start_date = rnr.month_start_date
GROUP BY 1,2,3,4

-------------------------------------------------------- One time update query ends here ----------------------------------------------------