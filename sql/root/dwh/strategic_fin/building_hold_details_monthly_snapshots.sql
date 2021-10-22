{{
    config(
        materialized="incremental"
    )
}}

-- Load hard bookable nights until month of August 2021, hard bookable nights was implemented in CDM table in the month
-- of July 2021 so starting August 2021 we can get it from CDM table (agg_unit_economics_monthly)

-- This SQL is to load hold bookable nights from

WITH get_month_dates AS
(
  -- This is to get the recent month start and end date
  SELECT DISTINCT d.month_start_date AS month_start_date
  , d.month_end_date AS month_end_date
  , d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.date < '2021-08-01'

  UNION ALL
  -- This is to get the previous month start and end date
  SELECT DISTINCT d.month_start_date AS month_start_date
  , d.month_end_date AS month_end_date
  , ADD_MONTHS(LAST_DAY(d.date, 'month'), +1) AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.date < '2021-08-01'
)

, valid_units_edge_case AS
(
  SELECT DISTINCT inquiry.unit_id
  FROM {{ source('core_data_models', 'dim_unit') }} AS units
  RIGHT JOIN {{ source('core_data_models', 'fact_inquiry_stage') }} AS inquiry ON inquiry.unit_id = units.id
  WHERE units.internal_ref = units.building_ref
)

, unit_date_windows AS
(
  SELECT DISTINCT
    units.id AS unit_id
    , units.building_ref
    , units.city
    , units.approx_dead_date
    , COALESCE(
      CONVERT_TIMEZONE('UTC', units.timezone, units.bookable_at::timestamp_ntz)::date
      , units.final_guest_ready_date
    ) AS unit_live_date
    , dates.snapshot_date
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS units
  JOIN get_month_dates AS dates ON dates.snapshot_date = units.snapshot_date
    AND ( DATE_TRUNC('month', dates.snapshot_date) <= DATE_TRUNC('month', units.approx_dead_date)
OR dates.snapshot_date = '2020-06-30'
    )
  WHERE
    units.internal_ref <> units.building_ref OR units.id IN (
      SELECT unit_id FROM valid_units_edge_case
    )
)

, get_hold_days AS
(
  SELECT DISTINCT unit_daily_snapshots.unit_id
  , units.building_ref
  , TO_DATE(unit_daily_snapshots.date) AS hold_date
  , units.snapshot_date
  FROM {{ source('cdm_snapshots', 'dim_unit_calendar_daily_snapshots') }} AS unit_daily_snapshots
  JOIN unit_date_windows AS units
    ON unit_daily_snapshots.unit_id = units.unit_id
     AND TO_DATE(
        unit_daily_snapshots.date
    ) BETWEEN units.unit_live_date AND units.approx_dead_date
    AND units.snapshot_date = unit_daily_snapshots.snapshot_date
  WHERE unit_daily_snapshots.date_status_derived = 'internal_hold'
    AND TO_DATE(unit_daily_snapshots.date) <= unit_daily_snapshots.snapshot_date
  ORDER BY unit_daily_snapshots.unit_id
    , hold_date
)

, get_building_daily_holds AS
(
  SELECT holds.building_ref
  , holds.hold_date
  , COUNT(*) AS daily_hold_units
  , holds.snapshot_date
  FROM get_hold_days AS holds
  GROUP BY holds.building_ref
  , holds.hold_date
  , holds.snapshot_date
)

, live_unit_counts AS
(
  SELECT units.building_ref
  , dates.date AS live_date
  , COUNT(DISTINCT units.unit_id) AS daily_live_units
  , units.snapshot_date
  , dates.month_start_date
  , dates.month_end_date
  FROM unit_date_windows AS units
  JOIN {{ source('core_data_models', 'dim_date') }} AS dates ON TO_DATE(dates.date) >= unit_live_date
      AND TO_DATE(dates.date) <= approx_dead_date
  WHERE dates.date <= units.snapshot_date
  GROUP BY units.building_ref
    , dates.date
    , units.snapshot_date
    , dates.month_start_date
    , dates.month_end_date
  ORDER BY units.building_ref
  , dates.date
)

, building_monthly_live_units AS
(
  SELECT lives.building_ref
  , lives.month_start_date
  , lives.month_end_date
  , lives.snapshot_date
  , SUM(lives.daily_live_units) AS monthly_live_nights
  FROM live_unit_counts AS lives
  GROUP BY lives.building_ref
  , lives.month_start_date
  , lives.month_end_date
  , lives.snapshot_date

)

, get_full_building_holds AS
(
  SELECT holds.building_ref
  , holds.hold_date
  , lives.daily_live_units AS live_unit_count
  , holds.daily_hold_units AS hold_unit_count
  , holds.snapshot_date
  FROM live_unit_counts AS lives
  JOIN get_building_daily_holds AS holds
    ON lives.building_ref = holds.building_ref
      AND holds.hold_date = lives.live_date
      AND lives.daily_live_units = holds.daily_hold_units
      AND holds.snapshot_date = lives.snapshot_date
  ORDER BY lives.live_date
  , holds.hold_date
)

, hold_date_groups AS
(
  SELECT
    ROW_NUMBER() OVER (
      PARTITION BY
           building_holds.building_ref, building_holds.snapshot_date
      ORDER BY building_holds.hold_date
    ) AS rn
    , DATEADD(
      day
      , -ROW_NUMBER() OVER (PARTITION BY building_holds.building_ref, building_holds.snapshot_date
                                         ORDER BY building_holds.hold_date), building_holds.hold_date) AS group_date
    , building_holds.hold_date
    , building_holds.building_ref
    , building_holds.snapshot_date
  FROM get_full_building_holds AS building_holds
)

, building_hold_details AS
(
  SELECT
    groups.building_ref
    , groups.snapshot_date
    , COUNT(*) AS consecutiveholddays
    , MIN(groups.hold_date) AS minDate
    , MAX(groups.hold_date) AS maxDate
  FROM hold_date_groups AS groups
  GROUP BY groups.building_ref
  , groups.snapshot_date
  , groups.group_date
  HAVING COUNT(*) >= 30
  ORDER BY building_ref
    , consecutiveholddays DESC
)


, city_for_building AS
(
  SELECT
  DISTINCT units.building_ref
  , units.city
  FROM {{ source('core_data_models', 'dim_unit') }} AS units
)


, building_monthly_holds AS
(
  SELECT groups.building_ref
  , DATE_TRUNC('month', groups.hold_date) AS month_start_date
  , LAST_DAY(month_start_date, 'month') AS month_end_date
  , holds.snapshot_date
  , COUNT(DISTINCT groups.hold_date) AS monthly_hold_nights
  , SUM(fb.hold_unit_count) AS monthly_total_hold_nights
  FROM hold_date_groups AS groups
  JOIN building_hold_details AS holds
    ON groups.building_ref = holds.building_ref
      AND groups.hold_date >= holds.minDate
      AND groups.hold_date <= holds.maxDate
      AND groups.snapshot_date = holds.snapshot_date
  JOIN get_full_building_holds AS fb
    ON groups.building_ref = fb.building_ref
AND groups.hold_date = fb.hold_date
      AND groups.snapshot_date = fb.snapshot_date
  GROUP BY 1, 2, 3, 4

)

SELECT DISTINCT
  COALESCE(holds.month_start_date, lives.month_start_date) AS month_start_date
  , COALESCE(holds.month_end_date, lives.month_end_date) AS month_end_date
  , COALESCE(holds.snapshot_date, lives.snapshot_date) AS as_at_date
  , city.city AS city
  , COALESCE(holds.building_ref, lives.building_ref) AS building_ref
  , COALESCE(holds.monthly_total_hold_nights, 0) AS hold_nights
  , COALESCE(lives.monthly_live_nights, 0) AS live_nights
  , (
    COALESCE(lives.monthly_live_nights, 0) - COALESCE(holds.monthly_total_hold_nights, 0)
  ) AS hard_bookable_nights
FROM building_monthly_live_units AS lives
FULL OUTER JOIN building_monthly_holds AS holds ON holds.building_ref = lives.building_ref
    AND lives.month_start_date = holds.month_start_date
    AND lives.month_end_date = holds.month_end_date
    AND lives.snapshot_date = holds.snapshot_date
LEFT JOIN
  city_for_building AS city ON COALESCE(holds.building_ref, lives.building_ref) = city.building_ref



{% if is_incremental() %}

  -- this filter will only be applied on an incremental run
  WHERE COALESCE(holds.snapshot_date, lives.snapshot_date) > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2020-05-31')

{% endif %}
ORDER BY as_at_date ASC, month_start_date ASC