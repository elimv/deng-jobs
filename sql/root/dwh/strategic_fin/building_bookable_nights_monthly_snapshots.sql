{{
    config(
        materialized="table"
    )
}}

-- Since hard bookable nights is calculated based on continuous 30 days full building hold, it can change for the month in
-- next leading months. Hence we have to look for the snapshot of particular month end and next month end to see the right
-- metric.

WITH get_month_dates AS
(

-- Hard bookable nights was added in agg_unit_economics_monthly on July 27th 2021 and hence we are loading data only
-- after that (starting August 31) directly from agg_unit_economics_monthly

  -- This gives the dates for current month for which data needs to be loaded
  SELECT DISTINCT d.month_start_date AS month_start_date
  , d.month_end_date AS month_end_date
  , d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.date >= '2021-08-01'
         AND DATE_TRUNC('month', d.date) = DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))

  UNION ALL
  -- This gives the dates for previous month for which data needs to be loaded
  SELECT DISTINCT d.month_start_date AS month_start_date
  , d.month_end_date AS month_end_date
  , ADD_MONTHS(LAST_DAY(d.date, 'month'), +1) AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.date >= '2021-08-01'
         AND DATE_TRUNC('month', d.date) = DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
)

SELECT DISTINCT d.month_start_date AS month_start_date
  , d.month_end_date AS month_end_Date
  , d.snapshot_date AS as_at_date
  , u.city AS city
  , u.building_ref AS building_ref
  , SUM(i.hard_bookable_nights) AS hard_bookable_nights
FROM {{ source('cdm_snapshots', 'agg_unit_economics_monthly_snapshots') }} AS i
JOIN get_month_dates AS d ON d.snapshot_date = i.snapshot_date
  AND i.month_date = d.month_start_date
  AND i.days_in_month = d.month_end_date
JOIN {{ source('core_data_models', 'dim_unit') }} AS u ON i.unit_id = u.id
WHERE i.hard_bookable_nights <> 0
GROUP BY 1, 2, 3, 4, 5


------- One time run to load data until July 2021 -------


/*
SELECT hold_nights.month_start_date
, hold_nights.month_end_Date
, hold_nights.as_at_date
, hold_nights.city
, hold_nights.building_ref
, SUM(hold_nights.hard_bookable_nights) AS hard_bookable_nights
FROM {{ ref('building_hold_details_monthly_snapshots') }} AS hold_nights
GROUP BY 1, 2, 3, 4, 5
*/
