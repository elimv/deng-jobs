{{
    config(
        materialized="incremental"
    )
}}

WITH get_quarter_dates AS (
  SELECT DISTINCT   DATE_TRUNC('quarter',d.date) AS quarter_start_date
  ,LAST_DAY(d.date, 'quarter') AS quarter_end_date
  ,LAST_DAY(d.date, 'quarter') AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE LAST_DAY(d.date, 'quarter') <= LAST_DAY(ADD_MONTHS(CURRENT_DATE(), -1), 'quarter')
  AND d.month_start_date >= '2020-07-01'

  UNION ALL

  SELECT DISTINCT
  DATE_TRUNC('quarter',d.date) AS quarter_start_date
  ,LAST_DAY(d.date, 'quarter') AS quarter_end_date
  ,'2020-06-30' AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE LAST_DAY(d.date, 'quarter') <= LAST_DAY(ADD_MONTHS(CURRENT_DATE(), -1), 'quarter')
  AND d.month_start_date < '2020-07-01'
)

SELECT DISTINCT d.quarter_start_date
  , d.quarter_end_date
  , d.snapshot_date AS as_at_date
  , du.city
  , CASE WHEN fi.rental_site_name IN ('Flatbook', 'Flatbook Website', 'Sonder Website', 'Sonder Direct', 'Sonder Instant Book')
        THEN 'Direct' ELSE 'Other' END AS channel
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
JOIN get_quarter_dates AS d ON d.snapshot_date = rev.snapshot_date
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
  AND fia.parent_inquiry_booked_at >= d.quarter_start_date
  AND fia.parent_inquiry_booked_at <= d.quarter_end_date
  AND rev.date_status_derived IN ('st_booked', 'lt_booked', 'Employee', 'Partner')

{% if is_incremental() %}

  -- this filter will only be applied on an incremental run
  WHERE as_at_date > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2020-05-31')

{% endif %}

GROUP BY quarter_start_date
        , quarter_end_date
        , as_at_date
        , du.city
        , channel


