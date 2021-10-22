{{
    config(
        materialized="incremental"
    )
}}

-- Since hard bookable nights is calculated based on continuous 30 days full building hold, it can change for the month in
-- leading month. Hence we have to look for the snapshot of particular month end and next month end to see the right
-- metric.

WITH get_month_dates AS
(

-- Hard bookable nights was added in agg_unit_economics_monthly on July 27th 2021 and hence we are loading data only
<<<<<<< HEAD
-- after that (starting August 2021) directly from agg_unit_economics_monthly
=======
-- after that (starting August 31) directly from agg_unit_economics_monthly
>>>>>>> 31c745222f94fb13cf1f436c4e33f9b4d10553b8

-- This gives the dates for current month for which data needs to be loaded
  SELECT DISTINCT d.month_start_date AS month_start_date
  , d.month_end_date AS month_end_date
  , d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.date >= '2021-08-01'
        AND DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))

  UNION ALL
-- This gives the dates for previous month for which data needs to be loaded
  SELECT DISTINCT d.month_start_date AS month_start_date
  , d.month_end_date AS month_end_date
  , ADD_MONTHS(LAST_DAY(d.date, 'month'), +1) AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.date >= '2021-08-01'
        AND DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
)

, final AS (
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
JOIN {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u ON i.unit_id = u.id
  AND u.snapshot_date = d.snapshot_date
WHERE i.hard_bookable_nights <> 0
GROUP BY 1, 2, 3, 4, 5

UNION ALL

SELECT hold_nights.month_start_date
, hold_nights.month_end_Date
, hold_nights.as_at_date
, hold_nights.city
, hold_nights.building_ref
, SUM(hold_nights.hard_bookable_nights) AS hard_bookable_nights
FROM {{ ref('building_hold_details_monthly_snapshots') }} AS hold_nights
<<<<<<< HEAD
WHERE hold_nights.month_start_date < '2021-08-01'
=======
WHERE hold_nights.month_start_date <= '2021-07-01'
>>>>>>> 31c745222f94fb13cf1f436c4e33f9b4d10553b8
GROUP BY 1, 2, 3, 4, 5

)
SELECT f.month_start_date
, f.month_end_Date
, f.as_at_date
, f.city
, f.building_ref
, f.hard_bookable_nights
FROM final AS f

{% if is_incremental() %}

  -- this filter will only be applied on an incremental run
  WHERE as_at_date  > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2020-05-31')

{% endif %}

