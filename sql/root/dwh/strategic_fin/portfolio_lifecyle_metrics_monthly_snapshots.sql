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

  UNION ALL

  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.month_end_date + 1 AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) = DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))

)

-- CTE to get contract units as of snapshot date of month end + 1
, contracted_units_cte AS (
  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END AS PRODUCT
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date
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
           , PRODUCT
           , u.deal_id
           , u.building_ref
           , u.availability_start_date
           , u.approx_dead_date
)

-- This CTE is to find all the units with internal_ref same as building_ref and have booking
, valid_units_edge_case AS
(
  SELECT DISTINCT u.unit_id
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
    , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END AS PRODUCT
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date
    , COUNT(DISTINCT u.id) AS live_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE
    ((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.month_end_date
AND AVAILABILITY_START_DATE <= d.month_end_date)
    AND APPROX_DEAD_DATE > d.month_end_date
    AND (u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case))
  GROUP BY d.month_start_date
           , d.month_end_date
           , d.snapshot_date
           , u.city
           , PRODUCT
           , u.deal_id
           , u.building_ref
           , u.availability_start_date
           , u.approx_dead_date
)

SELECT DISTINCT TO_DATE(COALESCE(cu.month_start_date, lu.month_start_date)) AS month_start_date
  , COALESCE(cu.month_end_date, lu.month_end_date) AS month_end_date
  , COALESCE(cu.as_at_date, lu.as_at_date) AS as_at_date
  , COALESCE(cu.city, lu.city) AS city
  , COALESCE(cu.product, lu.product) AS product
  , COALESCE(cu.deal_id, lu.deal_id) AS deal_id
  , COALESCE(cu.building_ref, lu.building_ref) AS building_ref
  , COALESCE(cu.AVAILABILITY_START_DATE, lu.AVAILABILITY_START_DATE) AS AVAILABILITY_START_DATE
  , COALESCE(cu.APPROX_DEAD_DATE, lu.APPROX_DEAD_DATE) AS APPROX_DEAD_DATE
  , COALESCE(SUM(contracted_units), 0) AS contracted_units
  , COALESCE(SUM(live_units), 0) AS live_units

FROM contracted_units_cte AS cu
FULL OUTER JOIN live_units_cte AS lu
  ON cu.month_start_date = lu.month_start_date
    AND cu.month_end_date = lu.month_end_date
    AND cu.as_at_date = lu.as_at_date
    AND cu.city = lu.city
    AND cu.product = lu.product
    AND cu.deal_id = lu.deal_id
    AND cu.building_ref = lu.building_ref
    AND cu.AVAILABILITY_START_DATE = lu.AVAILABILITY_START_DATE
    AND cu.APPROX_DEAD_DATE = lu.APPROX_DEAD_DATE

GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9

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

  UNION ALL

  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.month_end_date + 1 AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
)

-- CTE to get the units availability start date
, min_snapshot_date AS (
  SELECT LAST_DAY(MIN(min_date.snapshot_date), 'month') AS snapshot_date
  FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} AS min_date
)


-- CTE to get the contracted units for each month
, contracted_units_cte AS (

  SELECT DISTINCT
     d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END AS PRODUCT
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date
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
           , PRODUCT
           , u.deal_id
           , u.building_ref
           , u.availability_start_date
           , u.approx_dead_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

  UNION ALL

  SELECT DISTINCT dm.month_start_date
  , dm.month_end_date
  , d.snapshot_date AS as_at_date
  , u.city
  , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END AS PRODUCT
  , u.deal_id
  , u.building_ref
  , u.availability_start_date
  , u.approx_dead_date

  , COUNT(DISTINCT u.id) AS contracted_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN min_snapshot_date AS d ON d.snapshot_date = u.snapshot_date
  JOIN get_month_dates AS dm
       ON
    (
      (
        dm.month_end_date BETWEEN SIGN_DATE AND (
          CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date
        )
      ) OR
      (
        (
          dm.month_end_date BETWEEN SIGN_DATE AND AVAILABILITY_START_DATE
        ) AND (dm.month_end_date BETWEEN SIGN_DATE AND APPROX_DEAD_DATE)
      )
    )
  WHERE dm.snapshot_date < '2020-06-30'
  GROUP BY dm.month_start_date
    , dm.month_end_date
    , d.snapshot_date
    , u.city
    , PRODUCT
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date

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
    , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END AS PRODUCT
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date
    , COUNT(DISTINCT u.id) AS live_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  WHERE
    ((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.month_end_date
    AND AVAILABILITY_START_DATE <= d.month_end_date)
    AND APPROX_DEAD_DATE > d.month_end_date
    AND (u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case))
  GROUP BY d.month_start_date
           , d.month_end_date
           , d.snapshot_date
           , u.city
           , PRODUCT
           , u.deal_id
           , u.building_ref
           , u.availability_start_date
           , u.approx_dead_date

-- This part is to get the data before June 2020 since we don't have snapshots before 06/12/2020

  UNION ALL
  SELECT DISTINCT dm.month_start_date
  , dm.month_end_date
  , d.snapshot_date AS as_at_date
  , u.city
  , CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END AS PRODUCT
  , u.deal_id
  , u.building_ref
  , u.availability_start_date
  , u.approx_dead_date
  , COUNT(DISTINCT u.id) AS live_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN min_snapshot_date AS d ON d.snapshot_date = u.snapshot_date
  JOIN get_month_dates AS dm
    ON
      (
        (
          CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date
        ) <= dm.month_end_date
        AND AVAILABILITY_START_DATE <= dm.month_end_date)
      AND APPROX_DEAD_DATE > dm.month_end_date
  WHERE dm.snapshot_date < '2020-06-30'
        AND (
      u.internal_ref <> u.building_ref OR u.id IN (SELECT unit_id FROM valid_units_edge_case)
    )
  GROUP BY dm.month_start_date
           , dm.month_end_date
    , d.snapshot_date
    , u.city
    , PRODUCT
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date

)

SELECT DISTINCT TO_DATE(COALESCE(cu.month_start_date, lu.month_start_date)) AS month_start_date
  , COALESCE(cu.month_end_date, lu.month_end_date) AS month_end_date
  , COALESCE(cu.as_at_date, lu.as_at_date) AS as_at_date
  , COALESCE(cu.city, lu.city) AS city
  , COALESCE(cu.product, lu.product) AS product
  , COALESCE(cu.deal_id, lu.deal_id) AS deal_id
  , COALESCE(cu.building_ref, lu.building_ref) AS building_ref
  , COALESCE(cu.AVAILABILITY_START_DATE, lu.AVAILABILITY_START_DATE) AS AVAILABILITY_START_DATE
  , COALESCE(cu.APPROX_DEAD_DATE, lu.APPROX_DEAD_DATE) AS APPROX_DEAD_DATE
  , COALESCE(SUM(contracted_units), 0) AS contracted_units
  , COALESCE(SUM(live_units), 0) AS live_units

FROM contracted_units_cte AS cu
FULL OUTER JOIN live_units_cte AS lu
  ON cu.month_start_date = lu.month_start_date
    AND cu.month_end_date = lu.month_end_date
    AND cu.as_at_date = lu.as_at_date
    AND cu.city = lu.city
    AND cu.product = lu.product
    AND cu.deal_id = lu.deal_id
    AND cu.building_ref = lu.building_ref
    AND cu.AVAILABILITY_START_DATE = lu.AVAILABILITY_START_DATE
    AND cu.APPROX_DEAD_DATE = lu.APPROX_DEAD_DATE

GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9
-------------------------------------------------------- One time update query ends here ----------------------------------------------------
