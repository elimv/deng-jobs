{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='as_at_date'
    )
}}

/*
WITH get_quarter_end_date AS (
  SELECT DISTINCT LAST_DAY(d.date, 'quarter') AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE LAST_DAY(d.date, 'quarter') = LAST_DAY(ADD_MONTHS(CURRENT_DATE(), -1), 'quarter')
)

SELECT
  DATE_TRUNC('quarter', fia.parent_inquiry_booked_at::date) AS quarter_start_date
  , LAST_DAY(fia.parent_inquiry_booked_at, 'quarter') AS quarter_end_date
  , rev.snapshot_date AS as_at_date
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
JOIN get_quarter_end_date AS d ON d.snapshot_date = rev.snapshot_date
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
  AND fia.parent_inquiry_booked_at >= quarter_start_date
  AND fia.parent_inquiry_booked_at <= quarter_end_date
  AND quarter_end_date = rev.snapshot_date
GROUP BY quarter_start_date
        , quarter_end_date
        , as_at_date
*/
------------------------------------------------- One time update ran using below query ------------------------------------------



WITH get_quarter_start_date AS (
SELECT DISTINCT last_day(d.date, 'quarter') as snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
WHERE DATE_TRUNC('quarter', d.date) <= DATE_TRUNC('quarter', current_date())
)

, min_snapshot_date AS (
SELECT last_day(MIN(min_date.snapshot_date), 'month') AS snapshot_date
  FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} as min_date
)

SELECT
    DATE_TRUNC('quarter', fia.parent_inquiry_booked_at::date) AS quarter_start_date
  , last_day(fia.parent_inquiry_booked_at, 'quarter') AS quarter_end_date
  , rev.snapshot_date AS as_at_date
  , SUM(
    CASE WHEN rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee', 'Partner') THEN 1 ELSE 0 END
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
JOIN get_quarter_start_date d ON d.snapshot_date = rev.snapshot_date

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
AND fia.parent_inquiry_booked_at >= quarter_start_date
  AND fia.parent_inquiry_booked_at <= quarter_end_date
  AND quarter_end_date = rev.snapshot_date
GROUP BY quarter_start_date
        , quarter_end_date
        , as_at_date

UNION

SELECT
  DATE_TRUNC('quarter', fia.parent_inquiry_booked_at::date) AS quarter_start_date
  , LAST_DAY(fia.parent_inquiry_booked_at, 'quarter') AS quarter_end_date
  , rev.snapshot_date AS as_at_date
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
  AND quarter_start_date < rev.snapshot_date
  AND DATE_TRUNC('quarter', fia.parent_inquiry_booked_at::date) < '2020-04-01'
GROUP BY quarter_start_date
  , quarter_end_date
  , as_at_date

-------------------------------------------------------- One time update query ends here ----------------------------------------------------
