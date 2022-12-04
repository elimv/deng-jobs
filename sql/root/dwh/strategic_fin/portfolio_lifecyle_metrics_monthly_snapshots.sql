{{
    config(
        materialized="incremental"
    )
}}

-- CTE to get the snapshot date for previous month
WITH get_month_dates AS (
-- This gives the month end date for Snapshot date
  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
  AND d.month_start_date >= '2020-06-01'

-- This gives the month end + 1 date for Snapshot date
  UNION ALL

  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.month_end_date + 1 AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
  AND d.month_start_date >= '2020-06-01'

 -- This is to handle scenarios before June 2020 since snapshots are present only after that. All the data will be loaded
 -- from 30th June 2020 snapshots for the period before June 2020
  UNION ALL

  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , '2020-06-30' AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE d.month_start_date < '2020-06-01'

)

-- CTE to get contract units as of snapshot date of month end + 1
, contracted_units_cte AS (
  SELECT DISTINCT
    d.month_start_date AS month_start_date
    , d.month_end_date AS month_end_date
    , d.snapshot_date AS as_at_date
    , u.city
    , CASE WHEN u.property_type = 'hotel' THEN 'Hotel' ELSE 'MF' END AS product
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date
    , COALESCE(ul.lease_commencement_date,u.availability_start_date ) AS lease_commencement_date
    , u.bookable_at AS live_date
    , COUNT(DISTINCT u.id) AS contracted_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  -- This is to get deal won date, which will be used in case sign date is NULL for contracted/not live unit
  LEFT JOIN {{ source('core_data_models', 'dim_deal') }} AS deals on u.deal_id = deals.deal_id
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  LEFT JOIN {{ source('flatbook', 'unit_lifecycles') }} AS ul ON u.id = ul.unit_id
  WHERE
   ((
      d.month_end_date BETWEEN COALESCE(sign_date,TO_DATE(convert_timezone('America/Los_Angeles',deals.won_date))) AND (
        CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date
      )
    ) OR
      u.bookable_at is NULL
      )
      AND u.approx_dead_date > d.month_end_date
  GROUP BY d.month_start_date
           , d.month_end_date
           , d.snapshot_date
           , u.city
           , product
           , u.deal_id
           , u.building_ref
           , u.availability_start_date
           , u.approx_dead_date
           , ul.lease_commencement_date
           , u.bookable_at
)

-- This CTE is to find all the units with internal_ref same as building_ref and have booking
, valid_units_edge_case AS
(
  SELECT DISTINCT fi.unit_id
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
    , CASE WHEN u.property_type = 'hotel' THEN 'Hotel' ELSE 'MF' END AS product
    , u.deal_id
    , u.building_ref
    , u.availability_start_date
    , u.approx_dead_date
    , COALESCE(ul.lease_commencement_date,u.availability_start_date ) AS lease_commencement_date
    , u.bookable_at AS live_date
    , COUNT(DISTINCT u.id) AS live_units
  FROM {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS u
  JOIN get_month_dates AS d ON d.snapshot_date = u.snapshot_date
  LEFT JOIN {{ source('flatbook', 'unit_lifecycles') }} AS ul ON u.id = ul.unit_id
  WHERE
    ((CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date) <= d.month_end_date
AND u.availability_start_date <= d.month_end_date)
    AND u.approx_dead_date >= d.month_end_date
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
           , ul.lease_commencement_date
           , u.bookable_at
)
, live_contracted_units_information as
(
SELECT COALESCE(cu.month_start_date, lu.month_start_date) AS month_start_date
  , COALESCE(cu.month_end_date, lu.month_end_date) AS month_end_date
  , COALESCE(cu.as_at_date, lu.as_at_date) AS as_at_date
  , COALESCE(cu.city, lu.city) AS city
  , COALESCE(cu.product, lu.product) AS product
  , COALESCE(cu.deal_id, lu.deal_id) AS deal_id
  , COALESCE(cu.building_ref, lu.building_ref) AS building_ref
  , COALESCE(cu.availability_start_date, lu.availability_start_date) AS availability_start_date
  , COALESCE(cu.approx_dead_date, lu.approx_dead_date) AS approx_dead_date
  , COALESCE(cu.contracted_units, 0) AS contracted_units
  , COALESCE(lu.live_units, 0) AS live_units
  , COALESCE(cu.lease_commencement_date, lu.lease_commencement_date) AS lease_commencement_date
  , TO_DATE(convert_timezone('America/Los_Angeles',COALESCE(cu.live_date, lu.live_date))) AS live_date

FROM contracted_units_cte AS cu
FULL OUTER JOIN live_units_cte AS lu
  ON cu.month_start_date = lu.month_start_date
    AND cu.month_end_date = lu.month_end_date
    AND cu.as_at_date = lu.as_at_date
    AND cu.city = lu.city
    AND cu.product = lu.product
    AND cu.deal_id = lu.deal_id
    AND cu.building_ref = lu.building_ref
    AND cu.availability_start_date = lu.availability_start_date
    AND cu.approx_dead_date = lu.approx_dead_date
    AND cu.lease_commencement_date = lu.lease_commencement_date
    AND cu.live_date = lu.live_date
)

select distinct month_start_date
, month_end_date
, as_at_date
, city
, product
, deal_id
, building_ref
, max(availability_start_date) as availability_start_date
, max(approx_dead_date) as approx_dead_date
, max(lease_commencement_date) as lease_commencement_date
, max(live_date) as live_date
, sum(contracted_units) as contracted_units
, sum(live_units) as live_units

from live_contracted_units_information

{% if is_incremental() %}

  -- this filter will only be applied on an incremental run
  WHERE as_at_date  > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2020-05-31')

{% endif %}

GROUP BY month_start_date
, month_end_date
, as_at_date
, city
, product
, deal_id
, building_ref


