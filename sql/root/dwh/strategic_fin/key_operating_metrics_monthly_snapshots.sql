{{
    config(
        materialized="incremental"
    )
}}

-- CTE to get the snapshot date for previous month

WITH get_month_dates AS (
  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
  AND d.month_start_date >= '2020-06-01'

  UNION ALL

  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , '2020-06-30' AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.month_start_date < '2020-06-01'
)

-- CTE to get the units availability start date
, unit_date_windows AS (
  SELECT DISTINCT
    units.id AS unit_id
    , city
    , COALESCE(
      (CONVERT_TIMEZONE('UTC', units.timezone, units.bookable_at::timestamp_ntz)::date)
      , units.availability_start_date
    ) AS first_available_day
    , LEAST(CURRENT_DATE(), DATEADD('day', -1, units.approx_dead_date)) AS most_recent_available_day
    , units.snapshot_date
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS units
  JOIN get_month_dates AS d ON d.snapshot_date = units.snapshot_date
)

-- CTE to get occupied nights for the city
, occupied_night_cte AS (

  SELECT d.month_start_date
         , d.month_end_date
    , d.snapshot_date AS as_at_date
    , a.city
    , COUNT(*) AS occupied_nights
  FROM {{ source('cdm_snapshots', 'dim_unit_calendar_daily_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  JOIN unit_date_windows AS a ON u.unit_id = a.unit_id
    AND a.snapshot_date = u.snapshot_date
    AND d.month_start_date >= a.first_available_day
  WHERE u.date_status = 'booked'
        AND LAST_DAY(u.date, 'month') = d.month_end_date
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , a.city
)

-- CTE to get checkouts for the city
, checkouts_cte AS (
  SELECT d.month_start_date
         , d.month_end_date
    , d.snapshot_date AS as_at_date
    , i.city
    , COUNT(DISTINCT inquiry_id) AS checkouts
  FROM {{ source('cdm_snapshots', 'fact_inquiry_snapshots') }} AS i
  JOIN get_month_dates AS d ON i.snapshot_date = d.snapshot_date
  WHERE state_derived = 'booked'
        AND LAST_DAY(check_out_dt, 'month') = d.month_end_date
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , i.city)

-- CTE to get contract units as of snapshot date of month end + 1
, contracted_units_cte AS (
  SELECT DISTINCT d.month_start_date
                  , d.month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.id) AS contracted_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE
    (
      d.month_end_date BETWEEN SIGN_DATE AND (
        CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date
      )
    ) OR
    (
      (
        d.month_end_date BETWEEN sign_date AND availability_start_date
      ) AND (d.month_end_date BETWEEN sign_date AND approx_dead_date)
    )
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , u.city
)

-- This CTE is to find all the units with internal_ref same as building_ref and have booking
, valid_units_edge_case AS
(
  SELECT DISTINCT unit_id
  FROM {{ source('core_data_models', 'dim_unit') }} AS u
  RIGHT JOIN {{ source('core_data_models', 'fact_inquiry_stage') }} AS fi ON fi.unit_id = u.id
  WHERE internal_ref = building_ref
)

-- CTE to get the live units for each month
, live_units_cte AS (

  SELECT DISTINCT d.month_start_date
                  , d.month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.id) AS live_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE
    (
      (
        (
          CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date
        ) <= d.month_end_date
      ) AND u.availability_start_date <= d.month_end_date
    )
    AND u.approx_dead_date >= d.month_end_date
    AND (u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case))
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , u.city
)

-- CTE to get contract buildings as of snapshot date of month end + 1
, get_building_details AS (

  SELECT DISTINCT u.city
                  , d.snapshot_date
    , u.building_ref
    , MIN(CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) AS BOOKABLE_AT
    , MIN(availability_start_date) AS availability_start_date
    , MIN(sign_date) AS sign_date
    , MAX(approx_dead_date) AS approx_dead_date
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE (u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case))
  GROUP BY u.city, d.snapshot_date, building_ref
)

, contracted_buildings_cte AS (

  SELECT DISTINCT d.month_start_date
                  , d.month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.building_ref) AS contracted_buildings
  FROM get_building_details AS u
  JOIN get_month_dates AS d ON u.snapshot_date = d.snapshot_date
  WHERE (d.month_end_date BETWEEN sign_date AND u.bookable_at) OR
    (
      (
        d.month_end_date BETWEEN sign_date AND availability_start_date
      ) AND (d.month_end_date BETWEEN sign_date AND approx_dead_date)
    )
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , u.city
)

-- CTE to get live buildings

, live_buildings_cte AS (

  SELECT DISTINCT d.month_start_date
                  , d.month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.building_ref) AS live_buildings
  FROM get_building_details AS u
  JOIN get_month_dates AS d ON u.snapshot_date = d.snapshot_date
  WHERE ( u.bookable_at <= d.month_end_date AND availability_start_date <= d.month_end_date)
          AND approx_dead_date >= d.month_end_date
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , u.city

)

, room_nights_revenue AS
(
  SELECT d.month_start_date
         , d.month_end_date
    , d.snapshot_date AS as_at_date
    , du.city
    , SUM(
      CASE
        WHEN
          rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee', 'Partner') THEN 1
        ELSE 0
      END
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
  FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} AS rev
  JOIN get_month_dates AS d ON d.snapshot_date = rev.snapshot_date
  -- get units
  LEFT JOIN {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS du
    ON du.id = rev.unit_id
    AND d.snapshot_date = du.snapshot_date
  -- get inquiries
  LEFT JOIN {{ source('cdm_snapshots', 'fact_inquiry_snapshots') }} AS fi
    ON rev.date_status_id = fi.inquiry_id
      AND rev.table_source = fi.table_source
      AND d.snapshot_date = fi.snapshot_date
  LEFT JOIN {{ source('cdm_snapshots', 'fact_inquiry_adjustment_snapshots') }} AS fia
    ON fi.inquiry_id = fia.inquiry_id
      AND rev.table_source = fia.table_source
      AND d.snapshot_date = fia.snapshot_date
  WHERE 1 = 1
        AND fia.parent_inquiry_booked_at >= d.month_start_date
        AND fia.parent_inquiry_booked_at <= d.month_end_date
        AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee', 'Partner')
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , du.city

)


SELECT COALESCE(
      bn.month_start_date
      , ck.month_start_date
      , cu.month_start_date
      , cb.month_start_date
      , lu.month_start_date
      , lb.month_start_date
      , rnr.month_start_date
    ) AS month_start_date
  , COALESCE(
    bn.month_end_date
    , ck.month_end_date
    , cu.month_end_date
    , cb.month_end_date
    , lu.month_end_date
    , lb.month_end_date
    , rnr.month_end_date
  ) AS month_end_date
  , COALESCE(
    bn.as_at_date
    , ck.as_at_date
    , cu.as_at_date
    , cb.as_at_date
    , lu.as_at_date
    , lb.as_at_date
    , rnr.as_at_date
  ) AS as_at_date
  , COALESCE(bn.city, ck.city, cu.city, cb.city, lu.city, lb.city, rnr.city) AS city
  , SUM(bn.occupied_nights) AS occupied_nights
  , SUM(ck.checkouts) AS checkouts
  , SUM(rnr.room_nights) AS room_nights
  , SUM(rnr.room_revenue) AS room_revenue
  , SUM(cu.contracted_units) AS contracted_units
  , SUM(lu.live_units) AS live_units
  , SUM(cb.contracted_buildings) AS contracted_buildings
  , SUM(lb.live_buildings) AS live_buildings
FROM occupied_night_cte AS bn
FULL OUTER JOIN checkouts_cte AS ck ON bn.city = ck.city
  AND bn.month_start_date = ck.month_start_date

FULL OUTER JOIN contracted_units_cte AS cu ON bn.city = cu.city
                                              AND bn.month_start_date = cu.month_start_date

FULL OUTER JOIN contracted_buildings_cte AS cb ON bn.city = cb.city
                                                  AND bn.month_start_date = cb.month_start_date

FULL OUTER JOIN live_units_cte AS lu ON bn.city = lu.city
                                        AND bn.month_start_date = lu.month_start_date

FULL OUTER JOIN live_buildings_cte AS lb ON bn.city = lb.city
                                            AND bn.month_start_date = lb.month_start_date

FULL OUTER JOIN room_nights_revenue AS rnr ON bn.city = rnr.city
                                              AND bn.month_start_date = rnr.month_start_date


{% if is_incremental() %}

  -- this filter will only be applied on an incremental run
  WHERE COALESCE(
    bn.as_at_date
    , ck.as_at_date
    , cu.as_at_date
    , cb.as_at_date
    , lu.as_at_date
    , lb.as_at_date
    , rnr.as_at_date
  ) > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2020-05-31')

{% endif %}


GROUP BY 1, 2, 3, 4