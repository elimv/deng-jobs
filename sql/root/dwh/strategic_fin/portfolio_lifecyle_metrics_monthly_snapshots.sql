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

-- CTE to get contract units as of snapshot date of month end + 1
, contracted_units_cte AS (
SELECT DISTINCT u.city
  , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
where (d.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
group by u.city, PRODUCT, d.snapshot_date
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
  , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as live_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
 WHERE (( (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.snapshot_date) AND AVAILABILITY_START_DATE <= d.snapshot_date)
  AND APPROX_DEAD_DATE > d.snapshot_date
  and  (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, PRODUCT, d.snapshot_date
)

-- CTE to get contract buildings as of snapshot date of month end + 1

, get_building_details AS (

SELECT DISTINCT u.city
 , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, d.snapshot_date
, u.building_ref
, min(CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) as BOOKABLE_AT
, min(AVAILABILITY_START_DATE) as AVAILABILITY_START_DATE
, min(SIGN_DATE) as SIGN_DATE
, max(APPROX_DEAD_DATE) as APPROX_DEAD_DATE
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
where (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city,PRODUCT,d.snapshot_date,building_ref
)

, contracted_buildings_cte AS (

SELECT DISTINCT city
  , product
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref ) as contracted_buildings
from get_building_details u
  join get_month_dates d ON u.snapshot_date = d.snapshot_date
  join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
  where (d.snapshot_date between SIGN_DATE and u.bookable_at) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
  group by city
  , product
  , d.snapshot_date

)

-- CTE to get live buildings

, live_buildings_cte AS (

SELECT DISTINCT city
  , product
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref ) as live_buildings
from get_building_details u
  join get_month_dates d ON u.snapshot_date = d.snapshot_date
   WHERE ( u.bookable_at < d.snapshot_date AND AVAILABILITY_START_DATE < d.snapshot_date)
  AND APPROX_DEAD_DATE > d.snapshot_date
  group by city
  , product
  , d.snapshot_date

)

--select * from live_buildings_cte
--select * from checkouts_cte where month_start_date = '2021-06-01'
SELECT COALESCE(cu.city, cb.city, lu.city, lb.city) as city
, COALESCE(cu.product, cb.product, lu.product, lb.product) as product
, TO_DATE(COALESCE(cu.month_start_date, cb.month_start_date, lu.month_start_date, lb.month_start_date)) as month_start_date
, COALESCE(cu.month_end_date, cb.month_end_date, lu.month_end_date, lb.month_end_date) as month_end_date
, COALESCE(cu.as_at_date, cb.as_at_date, lu.as_at_date, lb.as_at_date) as as_at_date
, sum(contracted_units) as contracted_units
, sum(live_units) as live_units
, sum(contracted_buildings) as contracted_buildings
, sum(live_buildings) as live_buildings
FROM contracted_units_cte cu
FULL OUTER JOIN contracted_buildings_cte cb ON cu.city = cb.city
                               AND cu.product = cb.product
                               AND cu.month_start_date = cb.month_start_date

FULL OUTER JOIN live_units_cte lu ON cu.city = lu.city
                               AND cu.product = lu.product
                               AND cu.month_start_date = lu.month_start_date

FULL OUTER JOIN live_buildings_cte lb ON cu.city = lb.city
                               AND cu.product = lb.product
                               AND cu.month_start_date = lb.month_start_date
GROUP BY 1,2,3,4,5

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


-- CTE to get the contracted units for each month
, contracted_units_cte AS (

SELECT DISTINCT u.city
   , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
where (d.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
group by u.city, PRODUCT,d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL

  SELECT DISTINCT u.city
   , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, TO_DATE(DATE_TRUNC('month',dm.snapshot_date)) as month_start_date
, dm.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join min_snapshot_date d on d.snapshot_date = u.snapshot_date
join get_month_dates dm
on ((dm.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((dm.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (dm.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE)))
  where dm.snapshot_date < '2020-06-30'
group by u.city, PRODUCT,dm.snapshot_date, d.snapshot_date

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
   , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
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
  group by u.city, PRODUCT,d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL


SELECT DISTINCT u.city
   , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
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
  and  (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, PRODUCT, dm.snapshot_date, d.snapshot_date

)

-- CTE to get the contracted buildings for each month
, get_building_details AS (

SELECT DISTINCT u.city
   , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, d.snapshot_date
, u.building_ref
, min(CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) as BOOKABLE_AT
, min(AVAILABILITY_START_DATE) as AVAILABILITY_START_DATE
, min(SIGN_DATE) as SIGN_DATE
, max(APPROX_DEAD_DATE) as APPROX_DEAD_DATE
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date+1 = u.snapshot_date
where (u.internal_ref <> u.building_ref or u.id in (select unit_id from valid_units_edge_case))
  group by u.city, PRODUCT, d.snapshot_date,building_ref
)

, contracted_buildings_cte AS (

SELECT DISTINCT city
  ,PRODUCT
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
  ,PRODUCT
  , d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL

SELECT DISTINCT city
  ,PRODUCT
, TO_DATE(DATE_TRUNC('month',dm.snapshot_date)) as month_start_date
, dm.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.building_ref ) as contracted_buildings
from get_building_details u
join min_snapshot_date d ON u.snapshot_date = d.snapshot_date
join get_month_dates dm
on ((dm.snapshot_date between SIGN_DATE and  u.bookable_at ) or
((dm.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (dm.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE)))
  where dm.snapshot_date < '2020-06-30'
    group by city
  ,PRODUCT
  , dm.snapshot_date
  , d.snapshot_date
)

-- CTE to get live buildings

, live_buildings_cte AS (

SELECT DISTINCT city
  ,PRODUCT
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
  ,PRODUCT
  , d.snapshot_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

UNION ALL

SELECT DISTINCT city
  ,PRODUCT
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
  ,PRODUCT
  , dm.snapshot_date
  , d.snapshot_date

)
SELECT COALESCE(cu.city, cb.city, lu.city, lb.city) as city
, COALESCE(cu.product, cb.product, lu.product, lb.product) as product
, TO_DATE(COALESCE(cu.month_start_date, cb.month_start_date, lu.month_start_date, lb.month_start_date)) as month_start_date
, COALESCE(cu.month_end_date, cb.month_end_date, lu.month_end_date, lb.month_end_date) as month_end_date
, COALESCE(cu.as_at_date, cb.as_at_date, lu.as_at_date, lb.as_at_date) as as_at_date
, sum(contracted_units) as contracted_units
, sum(live_units) as live_units
, sum(contracted_buildings) as contracted_buildings
, sum(live_buildings) as live_buildings
FROM contracted_units_cte cu
FULL OUTER JOIN contracted_buildings_cte cb ON cu.city = cb.city
                               AND cu.product = cb.product
                               AND cu.month_start_date = cb.month_start_date

FULL OUTER JOIN live_units_cte lu ON cu.city = lu.city
                               AND cu.product = lu.product
                               AND cu.month_start_date = lu.month_start_date

FULL OUTER JOIN live_buildings_cte lb ON cu.city = lb.city
                               AND cu.product = lb.product
                               AND cu.month_start_date = lb.month_start_date
GROUP BY 1,2,3,4,5

-------------------------------------------------------- One time update query ends here ----------------------------------------------------