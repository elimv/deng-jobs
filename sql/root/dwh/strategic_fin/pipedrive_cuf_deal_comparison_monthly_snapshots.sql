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
  AND month_start_date >= '2021-08-01'

  UNION ALL
  -- This will give the day after month end of previous month (1st of current month)
  -- starting August 2021, no data will be loaded for the period before that
  SELECT DISTINCT (d.month_end_date + 1 ) AS snapshot_date
  FROM {{ source('core_data_models', 'dim_date') }} AS d
  WHERE DATE_TRUNC('month', d.date) <= DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
  AND month_start_date >= '2021-08-01'
  )

, deals AS
(
  SELECT DISTINCT
    TO_DATE(DATE_TRUNC('month', convert_timezone('America/Los_Angeles',deals.close_time))) AS signed_month
    , TO_DATE(convert_timezone('America/Los_Angeles',deals.close_time)) AS signed_date_pipedrive
    , CAST(deals.deal_id AS varchar) AS deal_id
    , deals.title
    , deals.status
    , deals.city
    , CASE WHEN deals.PROPERTY_TYPE = 'hotel' THEN 'hotel' ELSE 'MF' END AS MF_Hotel
    , deals.NUM_units_deal AS num_of_units_in_deal
    , TO_DATE(convert_timezone('America/Los_Angeles',deals.LEASE_COMMENCEMENT_DATE)) AS LEASE_COMMENCEMENT_DATE
    , TO_DATE(convert_timezone('America/Los_Angeles',deals.WON_TIME)) AS WON_DATE
    , dates.snapshot_date AS as_at_date
  FROM {{ source('core_data_models', 'dim_deal') }} AS deals
  JOIN get_month_dates AS dates ON TO_DATE(deals.close_time) <= dates.snapshot_date
  WHERE status = 'won'
)

, cuf_deals AS
(
  SELECT DISTINCT TO_DATE(DATE_TRUNC('month', convert_timezone('America/Los_Angeles',CUF.SIGN_DATE))) AS signed_month
                                     , TO_DATE(convert_timezone('America/Los_Angeles',CUF.SIGN_DATE)) AS signed_date_cuf
    , CAST(CUF.deal_id AS varchar) AS deal_id
    , TO_DATE(convert_timezone('America/Los_Angeles',COALESCE(ul.lease_commencement_date,cuf.availability_start_date ))) AS lease_commencement_date
    , TO_DATE(convert_timezone('America/Los_Angeles',cuf.bookable_at)) AS live_date
    , dates.snapshot_date AS as_at_date
  FROM
    {{ source('cdm_snapshots', 'dim_unit_snapshots') }} AS CUF
  JOIN get_month_dates AS dates ON cuf.snapshot_date = dates.snapshot_date
  LEFT JOIN {{ source('flatbook', 'unit_lifecycles') }} AS ul ON cuf.id = ul.unit_id
)

SELECT DISTINCT COALESCE(deals.as_at_date, cuf.as_at_date) AS as_at_date
  , COALESCE(deals.signed_month, cuf.signed_month) AS signed_month
  , deals.signed_date_pipedrive
  , cuf.signed_date_cuf
  , COALESCE(deals.deal_id, cuf.deal_id) AS deal_id
  , CASE WHEN (deals.deal_id IS NOT NULL AND cuf.deal_id IS NOT NULL)
      THEN 'Both'
    WHEN (deals.deal_id IS NOT NULL AND cuf.deal_id IS NULL)
      THEN 'Pipedrive/SF'
    WHEN (cuf.deal_id IS NOT NULL AND deals.deal_id IS NULL)
      THEN 'CUF'
  END AS system
  , deals.title
  , deals.status
  , deals.city
  , deals.MF_Hotel AS PRODUCT
  , deals.num_of_units_in_deal AS num_of_units_in_deal
  , deals.LEASE_COMMENCEMENT_DATE AS deals_lease_commencement_date
  , deals.WON_DATE
  , cuf.lease_commencement_date
  , cuf.live_date
FROM deals AS deals
FULL OUTER JOIN cuf_deals AS cuf ON deals.deal_id = cuf.deal_id

{% if is_incremental() %}

  -- this filter will only be applied on an incremental run
  WHERE COALESCE(deals.as_at_date, cuf.as_at_date) > IFNULL((SELECT MAX(as_at_date) FROM {{ this }}),'2021-08-31')

{% endif %}