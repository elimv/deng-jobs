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
  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) = DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
)

-- CTE to get the units availability start date
, unit_date_windows AS (
  SELECT
    units.id AS unit_id
    , city
    , COALESCE(
      (CONVERT_TIMEZONE('UTC', units.timezone, units.bookable_at::timestamp_ntz)::date)
      , units.availability_start_date
    ) AS first_available_day
    , LEAST(CURRENT_DATE(), DATEADD('day', -1, units.approx_dead_date)) AS most_recent_available_day
  FROM {{ source('core_data_models', 'dim_unit') }} AS units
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
    AND d.snapshot_date >= a.first_available_day
  WHERE date_status = 'booked'
        AND LAST_DAY(u.date, 'month') = d.snapshot_date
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
        d.month_end_date BETWEEN SIGN_DATE AND AVAILABILITY_START_DATE
      ) AND (d.month_end_date BETWEEN SIGN_DATE AND APPROX_DEAD_DATE)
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
  RIGHT JOIN PROD_REPL.CORE_DATA_MODELS.fact_inquiry_stage AS fi ON fi.unit_id = u.id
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
      ) AND AVAILABILITY_START_DATE <= d.month_end_date
    )
    AND APPROX_DEAD_DATE > d.month_end_date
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
    , MIN(AVAILABILITY_START_DATE) AS AVAILABILITY_START_DATE
    , MIN(SIGN_DATE) AS SIGN_DATE
    , MAX(APPROX_DEAD_DATE) AS APPROX_DEAD_DATE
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
  WHERE (d.month_end_date BETWEEN SIGN_DATE AND u.bookable_at) OR
    (
      (
        d.month_end_date BETWEEN SIGN_DATE AND AVAILABILITY_START_DATE
      ) AND (d.month_end_date BETWEEN SIGN_DATE AND APPROX_DEAD_DATE)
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
  WHERE ( u.bookable_at < d.snapshot_date AND AVAILABILITY_START_DATE < d.snapshot_date)
          AND APPROX_DEAD_DATE > d.snapshot_date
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
  LEFT JOIN {{ source('core_data_models', 'dim_unit') }} AS du
    ON du.id = rev.unit_id
  LEFT JOIN {{ source('flatbook', 'units') }} AS u
    ON du.id = u.id
  -- get inquiries
  LEFT JOIN prod_repl.core_data_models.fact_inquiry AS fi
    ON rev.date_status_id = fi.inquiry_id
      AND rev.table_source = fi.table_source
      AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee', 'Partner')
  LEFT JOIN prod_repl.core_data_models.fact_inquiry_adjustment AS fia
    ON fi.inquiry_id = fia.inquiry_id
      AND rev.table_source = fia.table_source
  WHERE 1 = 1
        AND fia.parent_inquiry_booked_at >= month_start_date
    AND fia.parent_inquiry_booked_at <= month_end_date
    AND month_end_date = rev.snapshot_date
  GROUP BY d.month_start_date
           , d.month_end_date
    , d.snapshot_date
    , du.city

)


SELECT COALESCE(bn.city, ck.city, cu.city, cb.city, lu.city, lb.city, rnr.city) AS city
  , TO_DATE(
    COALESCE(
      bn.month_start_date
      , ck.month_start_date
      , cu.month_start_date
      , cb.month_start_date
      , lu.month_start_date
      , lb.month_start_date
      , rnr.month_start_date
    )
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
  , SUM(occupied_nights) AS occupied_nights
  , SUM(checkouts) AS checkouts
  , SUM(room_nights) AS room_nights
  , SUM(room_revenue) AS room_revenue
  , SUM(contracted_units) AS contracted_units
  , SUM(live_units) AS live_units
  , SUM(contracted_buildings) AS contracted_buildings
  , SUM(live_buildings) AS live_buildings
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
GROUP BY 1, 2, 3, 4

*/
------------------------------------------------- One time update ran using below query ------------------------------------------

-- CTE to get the snapshot date for previous month

WITH get_month_dates AS (
  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
)

-- CTE to get the units availability start date
, min_snapshot_date AS (
  SELECT LAST_DAY(MIN(min_date.snapshot_date), 'month') AS snapshot_date
  FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} AS min_date
)

-- CTE to get the units availability start date
, unit_date_windows AS (
  SELECT units.id AS unit_id
  , city
  , COALESCE(
    (CONVERT_TIMEZONE('UTC', units.timezone, units.bookable_at::timestamp_ntz)::date)
    , units.availability_start_date
  ) AS first_available_day
  , LEAST(CURRENT_DATE(), DATEADD('day', -1, units.approx_dead_date)) AS most_recent_available_day
  FROM {{ source('core_data_models', 'dim_unit') }} AS units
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
    AND d.month_end_date >= a.first_available_day
  WHERE date_status = 'booked'
        AND LAST_DAY(u.date, 'month') = d.month_end_date
  GROUP BY d.month_start_date
  , d.month_end_date
  , d.snapshot_date
  , a.city

  -- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020
  UNION ALL

  SELECT d.month_start_date
  , d.month_end_date
  , dm.snapshot_date AS as_at_date
  , a.city
  , COUNT(*) AS occupied_nights
  FROM {{ source('cdm_snapshots', 'dim_unit_calendar_daily_snapshots') }} AS u
  JOIN min_snapshot_date AS dm ON dm.snapshot_date = u.snapshot_date
  JOIN unit_date_windows AS a ON u.unit_id = a.unit_id
  JOIN get_month_dates AS d ON
      d.month_end_date >= a.first_available_day
  WHERE date_status = 'booked'
        AND LAST_DAY(u.date, 'month') <= d.month_end_date
    AND d.month_end_date < '2020-06-01'
  GROUP BY d.month_start_date
  , d.month_end_date
  , dm.snapshot_date
  , a.city
)

-- CTE to get checkouts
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
  , i.city

  -- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020
  UNION ALL

  SELECT d.month_start_date
  , d.month_end_date
  , dm.snapshot_date AS as_at_date
  , i.city
  , COUNT(DISTINCT i.inquiry_id) AS checkouts
  FROM {{ source('cdm_snapshots', 'fact_inquiry_snapshots') }} AS i
  JOIN min_snapshot_date AS dm ON i.snapshot_date = dm.snapshot_date
  JOIN get_month_dates AS d ON LAST_DAY(i.check_out_dt, 'month') < d.month_end_date
                                         AND d.month_end_date < '2020-06-01'
  WHERE i.state_derived = 'booked'
  GROUP BY d.month_start_date
  , d.month_end_date
  , dm.snapshot_date
  , i.city
)

-- CTE to get the contracted units for each month
, contracted_units_cte AS (

  SELECT DISTINCT d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.id) AS contracted_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE
    (
      d.snapshot_date BETWEEN SIGN_DATE AND (
        CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date
      )
    ) OR
    ((d.snapshot_date BETWEEN SIGN_DATE AND AVAILABILITY_START_DATE)
       AND (d.snapshot_date BETWEEN SIGN_DATE AND APPROX_DEAD_DATE))
  GROUP BY d.month_start_date
    , d.month_end_date
    , d.snapshot_date
    , u.city

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

  UNION ALL

  SELECT DISTINCT d.month_start_date
  , d.month_end_date
  , dm.snapshot_date AS as_at_date
  , u.city
  , COUNT(DISTINCT u.id) AS contracted_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN min_snapshot_date AS dm ON dm.snapshot_date = u.snapshot_date
  JOIN get_month_dates AS d
        ON
    (
      d.month_end_date BETWEEN SIGN_DATE AND (
        CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date
      )
    ) OR
    ((d.month_end_date BETWEEN SIGN_DATE AND AVAILABILITY_START_DATE)
       AND (d.month_end_date BETWEEN SIGN_DATE AND APPROX_DEAD_DATE))
  WHERE d.month_end_date < '2020-06-30'
  GROUP BY d.month_start_date
    , d.month_end_date
    , dm.snapshot_date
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

  SELECT DISTINCT d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.id) AS live_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE
    ((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.snapshot_date
     AND AVAILABILITY_START_DATE <= d.snapshot_date)
    AND APPROX_DEAD_DATE > d.snapshot_date
    AND (u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case))
  GROUP BY d.month_start_date
           , d.month_end_date
           , d.snapshot_date
           , u.city

  -- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020
  UNION ALL

  SELECT DISTINCT d.month_start_date
  , d.month_end_date
  , dm.snapshot_date AS as_at_date
  , u.city
  , COUNT(DISTINCT u.id) AS live_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN min_snapshot_date AS dm ON dm.snapshot_date = u.snapshot_date
  JOIN get_month_dates AS d
    ON
      ((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.month_end_date
        AND AVAILABILITY_START_DATE <= d.month_end_date)
       AND APPROX_DEAD_DATE > d.month_end_date
  WHERE d.month_end_date < '2020-06-30'
         AND (
      u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case)
    )
  GROUP BY d.month_start_date
           , d.month_end_date
    , dm.snapshot_date
    , u.city
)

-- CTE to get the contracted buildings for each month
, get_building_details AS (
  SELECT DISTINCT u.city
  , d.snapshot_date
  , u.building_ref
  , MIN(CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) AS BOOKABLE_AT
  , MIN(AVAILABILITY_START_DATE) AS AVAILABILITY_START_DATE
  , MIN(SIGN_DATE) AS SIGN_DATE
  , MAX(APPROX_DEAD_DATE) AS APPROX_DEAD_DATE
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE (u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case))
  GROUP BY u.city, d.snapshot_date, building_ref
)

, contracted_buildings_cte AS (

  SELECT DISTINCT d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.building_ref ) AS contracted_buildings
  FROM get_building_details AS u
  JOIN get_month_dates AS d ON u.snapshot_date = d.snapshot_date
  WHERE (d.month_end_date BETWEEN SIGN_DATE AND u.bookable_at ) OR
          (
    (
      d.month_end_date BETWEEN SIGN_DATE AND AVAILABILITY_START_DATE
    ) AND (d.month_end_date BETWEEN SIGN_DATE AND APPROX_DEAD_DATE)
  )
  GROUP BY d.month_start_date
    , d.month_end_date
    , d.snapshot_date
    , u.city

  -- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020
  UNION ALL

  SELECT DISTINCT d.month_start_date
    , d.month_end_date
    , dm.snapshot_date AS as_at_date
    , u.city
    , COUNT(DISTINCT u.building_ref ) AS contracted_buildings
  FROM get_building_details AS u
  JOIN min_snapshot_date AS dm ON u.snapshot_date = dm.snapshot_date
  JOIN get_month_dates AS d
        ON (d.month_end_date BETWEEN SIGN_DATE AND u.bookable_at ) OR
    ((d.month_end_date BETWEEN SIGN_DATE AND AVAILABILITY_START_DATE)
       AND (d.month_end_date BETWEEN SIGN_DATE AND APPROX_DEAD_DATE))
  WHERE d.month_end_date < '2020-06-30'
  GROUP BY d.month_start_date
    , d.month_end_date
    , dm.snapshot_date
    , u.city
)

-- CTE to get live buildings

, live_buildings_cte AS (

  SELECT DISTINCT d.month_start_date
    , d.month_end_date
    , d.snapshot_date AS as_At_date
    , u.city
    , COUNT(DISTINCT u.building_ref ) AS live_buildings
  FROM get_building_details AS u
  JOIN get_month_dates AS d ON u.snapshot_date = d.snapshot_date
  WHERE ( u.bookable_at <= d.month_end_date
    AND AVAILABILITY_START_DATE <= d.month_end_date)
     AND APPROX_DEAD_DATE > d.month_end_date
  GROUP BY d.month_start_date
           , d.month_end_date
           , d.snapshot_date
           , u.city

  -- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020
  UNION ALL

  SELECT DISTINCT d.month_start_date
    , d.month_end_date
    , dm.snapshot_date AS as_At_date
    , u.city
    , COUNT(DISTINCT u.building_ref ) AS contracted_buildings
  FROM get_building_details AS u
  JOIN min_snapshot_date AS dm ON u.snapshot_date = dm.snapshot_date
  JOIN get_month_dates AS d
        ON ( u.bookable_at <= d.snapshot_date
         AND AVAILABILITY_START_DATE <= d.month_end_date)
       AND APPROX_DEAD_DATE > d.month_end_date
  WHERE d.month_end_date < '2020-06-30'
  GROUP BY d.month_start_date
    , d.month_end_date
    , dm.snapshot_date
    , u.city
)

, room_nights_revenue AS
(
  SELECT d.month_start_date
    , d.month_end_date
    , d.snapshot_date AS as_At_date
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
  LEFT JOIN {{ source('core_data_models', 'dim_unit') }} AS du
    ON du.id = rev.unit_id
  LEFT JOIN {{ source('flatbook', 'units') }} AS u
    ON du.id = u.id
  -- get inquiries
  LEFT JOIN {{ source('core_data_models', 'fact_inquiry') }} AS fi
    ON rev.date_status_id = fi.inquiry_id
        AND rev.table_source = fi.table_source
       AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee', 'Partner')
  LEFT JOIN {{ source('core_data_models', 'fact_inquiry_adjustment') }} AS fia
    ON fi.inquiry_id = fia.inquiry_id
        AND rev.table_source = fia.table_source
  WHERE 1 = 1
         AND fia.parent_inquiry_booked_at >= month_start_date
    AND fia.parent_inquiry_booked_at <= month_end_date
    AND month_end_date = rev.snapshot_date
  GROUP BY d.month_start_date
    , d.month_end_date
    , d.snapshot_date
    , du.city

-- We have to add this section to get data before Jun 20. Snapshot table contains data only after Jun 12 2020
-- , so for the periods before June 20, we are using snapshot as of Jun 30, 2020

  UNION

  SELECT DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) AS month_start_date
    , LAST_DAY(fia.parent_inquiry_booked_at, 'month') AS month_end_date
    , rev.snapshot_date AS as_at_date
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
  JOIN min_snapshot_date AS d ON d.snapshot_date = rev.snapshot_date
  LEFT JOIN {{ source('core_data_models', 'dim_unit') }} AS du
    ON du.id = rev.unit_id
  LEFT JOIN {{ source('flatbook', 'units') }} AS u
    ON du.id = u.id
  -- get inquiries
  LEFT JOIN {{ source('core_data_models', 'fact_inquiry') }} AS fi
    ON rev.date_status_id = fi.inquiry_id
        AND rev.table_source = fi.table_source
       AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee', 'Partner')
  LEFT JOIN {{ source('core_data_models', 'fact_inquiry_adjustment') }} AS fia
    ON fi.inquiry_id = fia.inquiry_id
        AND rev.table_source = fia.table_source
  WHERE 1 = 1
    AND month_end_date < rev.snapshot_date
    AND DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) < '2020-06-01'
  GROUP BY month_start_date
    , month_end_date
    , as_at_date
    , du.city

)

SELECT COALESCE(bn.city, ck.city, cu.city, cb.city, lu.city, lb.city, rnr.city) AS city
  , TO_DATE(
    COALESCE(
      bn.month_start_date
      , ck.month_start_date
      , cu.month_start_date
      , cb.month_start_date
      , lu.month_start_date
      , lb.month_start_date
      , rnr.month_start_date
    )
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
  , SUM(occupied_nights) AS occupied_nights
  , SUM(checkouts) AS checkouts
  , SUM(room_nights) AS room_nights
  , SUM(room_revenue) AS room_revenue
  , SUM(contracted_units) AS contracted_units
  , SUM(live_units) AS live_units
  , SUM(contracted_buildings) AS contracted_buildings
  , SUM(live_buildings) AS live_buildings
FROM occupied_night_cte AS bn
FULL OUTER JOIN checkouts_cte AS ck ON bn.city = ck.city
  AND bn.month_start_date = ck.month_start_date
  AND bn.month_end_date = ck.month_end_date
  AND bn.as_at_date = ck.as_at_date

FULL OUTER JOIN contracted_units_cte AS cu ON bn.city = cu.city
                                              AND bn.month_start_date = cu.month_start_date
    AND bn.month_end_date = cu.month_end_date
    AND bn.as_at_date = cu.as_at_date

FULL OUTER JOIN contracted_buildings_cte AS cb ON bn.city = cb.city
                                                  AND bn.month_start_date = cb.month_start_date
    AND bn.month_end_date = cb.month_end_date
    AND bn.as_at_date = cb.as_at_date

FULL OUTER JOIN live_units_cte AS lu ON bn.city = lu.city
                                        AND bn.month_start_date = lu.month_start_date
    AND bn.month_end_date = lu.month_end_date
    AND bn.as_at_date = lu.as_at_date

FULL OUTER JOIN live_buildings_cte AS lb ON bn.city = lb.city
                                            AND bn.month_start_date = lb.month_start_date
    AND bn.month_end_date = lb.month_end_date
    AND bn.as_at_date = lb.as_at_date

FULL OUTER JOIN room_nights_revenue AS rnr ON bn.city = rnr.city
                                              AND bn.month_start_date = rnr.month_start_date
    AND bn.month_end_date = rnr.month_end_date
    AND bn.as_at_date = rnr.as_at_date
GROUP BY 1, 2, 3, 4


-------------------------------------------------------- One time update query ends here ----------------------------------------------------
