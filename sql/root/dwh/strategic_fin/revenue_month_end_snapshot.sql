{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='as_at_date'
    )
}}
/*
WITH get_month_end_date AS (
SELECT DISTINCT ADD_MONTHS(last_day(d.date, 'month'),-1) as snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
WHERE DATE_TRUNC('month',d.date) = DATE_TRUNC('month',current_date())
)


SELECT
    DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) AS month_start_date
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
FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} AS rev
JOIN get_month_end_date d ON d.snapshot_date = rev.snapshot_date
-- get units
LEFT JOIN {{ source('core_data_models', 'dim_unit') }} AS du
  ON du.id = rev.unit_id
LEFT JOIN {{ source('flatbook', 'units') }} AS u
  ON du.id = u.id
-- get inquiries
LEFT JOIN {{ source('core_data_models', 'fact_inquiry') }} AS fi
  ON rev.date_status_id = fi.inquiry_id
AND rev.table_source = fi.table_source
     AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner')
LEFT JOIN {{ source('core_data_models', 'fact_inquiry_adjustment') }} AS fia
  ON fi.inquiry_id = fia.inquiry_id
AND rev.table_source = fia.table_source
WHERE 1 = 1
AND fia.parent_inquiry_booked_at >= month_start_date
  AND fia.parent_inquiry_booked_at <= month_end_date
  AND month_end_date = rev.snapshot_date
GROUP BY month_start_date
        , month_end_date
        , as_at_date
*/
------------------------------------------------- One time update ran using below query ------------------------------------------

WITH get_month_end_date AS (
SELECT DISTINCT ADD_MONTHS(last_day(d.date, 'month'),-1) as snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
WHERE DATE_TRUNC('month',d.date) <= DATE_TRUNC('month',current_date())
)

, min_snapshot_date AS (
SELECT last_day(MIN(min_date.snapshot_date), 'month') AS snapshot_date
  FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} as min_date
)

SELECT
    DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) AS month_start_date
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
FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} AS rev
JOIN get_month_end_date d ON d.snapshot_date = rev.snapshot_date
-- get units
LEFT JOIN {{ source('core_data_models', 'dim_unit') }} AS du
  ON du.id = rev.unit_id
LEFT JOIN {{ source('flatbook', 'units') }} AS u
  ON du.id = u.id
-- get inquiries
LEFT JOIN {{ source('core_data_models', 'fact_inquiry') }} AS fi
  ON rev.date_status_id = fi.inquiry_id
AND rev.table_source = fi.table_source
     AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner')
LEFT JOIN {{ source('core_data_models', 'fact_inquiry_adjustment') }} AS fia
  ON fi.inquiry_id = fia.inquiry_id
AND rev.table_source = fia.table_source
WHERE 1 = 1
AND fia.parent_inquiry_booked_at >= month_start_date
  AND fia.parent_inquiry_booked_at <= month_end_date
 -- AND date_trunc('month', fia.parent_inquiry_booked_at::date) >= '2018-01-01'
  AND month_end_date = rev.snapshot_date
GROUP BY month_start_date
        , month_end_date
        , as_at_date

-- We have to add this section to get data before Jun 20. Snapshot table contains data only after Jun 12 2020
-- , so for the periods before June 20, we are using snapshot as of Jun 30, 2020

UNION

SELECT
    DATE_TRUNC('month', fia.parent_inquiry_booked_at::date) AS month_start_date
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
FROM {{ source('cdm_snapshots', 'agg_unit_economics_daily_snapshots') }} AS rev
JOIN min_snapshot_date as d ON d.snapshot_date = rev.snapshot_date
LEFT JOIN {{ source('core_data_models', 'dim_unit') }} AS du
  ON du.id = rev.unit_id
LEFT JOIN {{ source('flatbook', 'units') }} AS u
  ON du.id = u.id
-- get inquiries
LEFT JOIN {{ source('core_data_models', 'fact_inquiry') }} AS fi
  ON rev.date_status_id = fi.inquiry_id
AND rev.table_source = fi.table_source
     AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee','Partner')
LEFT JOIN {{ source('core_data_models', 'fact_inquiry_adjustment') }} AS fia
  ON fi.inquiry_id = fia.inquiry_id
AND rev.table_source = fia.table_source
WHERE 1 = 1
  AND month_end_date < rev.snapshot_date
 -- and date_trunc('month', fia.parent_inquiry_booked_at::date) >= '2018-01-01'
 and date_trunc('month', fia.parent_inquiry_booked_at::date) < '2020-06-01'
GROUP BY month_start_date
        , month_end_date
        , as_at_date

-------------------------------------------------------- One time update query ends here ----------------------------------------------------