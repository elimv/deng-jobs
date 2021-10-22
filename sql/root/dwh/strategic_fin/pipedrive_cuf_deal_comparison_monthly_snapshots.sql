{{
    config(
        materialized="incremental"
    )
}}


WITH get_month_dates AS (
  -- This gives the month end date for previous month starting August 2021, no data will be loaded for the period before that
  SELECT DISTINCT d.month_end_date AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
<<<<<<< HEAD
  AND month_start_date >= '2021-08-01'

=======
  AND month_end_date >= '2021-08-31'
>>>>>>> 31c745222f94fb13cf1f436c4e33f9b4d10553b8

  UNION ALL
  -- This will give the day after month end of previous month (1st of current month)
  -- starting August 2021, no data will be loaded for the period before that
  SELECT DISTINCT (d.month_end_date + 1 ) AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
<<<<<<< HEAD
  AND month_start_date >= '2021-08-01'
=======
  AND month_end_date >= '2021-08-31'
>>>>>>> 31c745222f94fb13cf1f436c4e33f9b4d10553b8
)

, pipedrive_deals AS
(
  SELECT DISTINCT
    TO_DATE(DATE_TRUNC('month', deals.close_time)) AS signed_month
    , TO_DATE(deals.close_time) AS signed_date_pipedrive
    , CAST(deals.deal_id AS varchar) AS deal_id
    , deals.title
    , deals.status
    , deals.city
    , CASE WHEN deals.PROPERTY_TYPE = 'hotel' THEN 'hotel' ELSE 'MF' END AS MF_Hotel
    , deals.NUM_units_deal AS num_of_units_in_deal
    , TO_DATE(deals.LEASE_COMMENCEMENT_DATE) AS LEASE_COMMENCEMENT_DATE
    , TO_DATE(deals.WON_TIME) AS WON_DATE
    , dates.snapshot_date AS as_at_date
  FROM {{ source('core_data_models', 'dim_deal') }} AS deals
  JOIN get_month_dates AS dates ON TO_DATE(deals.close_time) <= dates.snapshot_date
  WHERE status = 'won'
)

, cuf_deals AS
(
  SELECT DISTINCT TO_DATE(DATE_TRUNC('month', CUF.SIGN_DATE)) AS signed_month
                                     , TO_DATE(CUF.SIGN_DATE) AS signed_date_cuf
    , CAST(CUF.deal_id AS varchar) AS deal_id
    , dates.snapshot_date AS as_at_date
  FROM
    {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS CUF
  JOIN get_month_dates AS dates ON cuf.snapshot_date = dates.snapshot_date
)

SELECT COALESCE(pipedrive.as_at_date, cuf.as_at_date) AS as_at_date
  , COALESCE(pipedrive.signed_month, cuf.signed_month) AS signed_month
  , pipedrive.signed_date_pipedrive
  , cuf.signed_date_cuf
  , COALESCE(pipedrive.deal_id, cuf.deal_id) AS deal_id
  , CASE WHEN (pipedrive.deal_id IS NOT NULL AND cuf.deal_id IS NOT NULL)
      THEN 'Both'
    WHEN (pipedrive.deal_id IS NOT NULL AND cuf.deal_id IS NULL)
      THEN 'Pipedrive'
    WHEN (cuf.deal_id IS NOT NULL AND pipedrive.deal_id IS NULL)
      THEN 'CUF'
  END AS system
  , pipedrive.title
  , pipedrive.status
  , pipedrive.city
  , pipedrive.MF_Hotel AS PRODUCT
  , pipedrive.num_of_units_in_deal AS num_of_units_in_deal
  , pipedrive.LEASE_COMMENCEMENT_DATE
  , pipedrive.WON_DATE
FROM pipedrive_deals AS pipedrive
FULL OUTER JOIN cuf_deals AS cuf ON pipedrive.deal_id = cuf.deal_id

{% if is_incremental() %}

  -- this filter will only be applied on an incremental run
<<<<<<< HEAD
  WHERE COALESCE(pipedrive.as_at_date, cuf.as_at_date) > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2021-08-31')
=======
  WHERE COALESCE(pipedrive.as_at_date, cuf.as_at_date) > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2021-07-31')
>>>>>>> 31c745222f94fb13cf1f436c4e33f9b4d10553b8

{% endif %}