{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}

--this CTE is to convert all the revenues in USD before calculating the comming
WITH total_monthly_revenue_usd AS
(
  SELECT DATE_TRUNC('month', TO_DATE(pr.departure_date, 'YYYYMMDD')) AS month_date
  , TRY_TO_DECIMAL(pr.total_revenue) * 0.01 AS total_revenue_local
  , pr.TRANSACTION_CURRENCY_CODE
  , total_revenue_local * COALESCE(
    c.rolling_average_rate, cp.rolling_average_rate
  ) AS total_revenue_usd
  FROM {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr
  LEFT JOIN {{ source('core_data_models','dim_currency')}} AS c ON c.currency_code = pr.TRANSACTION_CURRENCY_CODE
                                                   AND c.date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
  LEFT JOIN
    {{ source('core_data_models','dim_currency_planning')}} AS cp ON cp.currency_code = pr.TRANSACTION_CURRENCY_CODE
                                                     AND cp.date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
  WHERE snapshot_date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
)

--This is to get total revenue for the period
, monthly_total_revenue AS
(
  SELECT SUM(r.total_revenue_usd) AS monthly_revenue_usd
  FROM total_monthly_revenue_usd AS r
)

--Convert hotelnet commission revenue limit in USD
, hotelnet_commission_rate AS
(
  SELECT
    hc.minimum_amount * COALESCE(c.rolling_average_rate, cp.rolling_average_rate) AS minimum_amount
    , hc.maximum_amount * COALESCE(
      c.rolling_average_rate, cp.rolling_average_rate
    ) AS maximum_amount
    , hc.comm_pct_commissionable_rate
    , hc.comm_pct_non_commissionable_rate
  FROM {{ source('utils','onyx_hotelnet_comm')}} AS hc
  LEFT JOIN {{ source('core_data_models','dim_currency')}} AS c ON hc.currency = c.currency_code
                                                   AND c.date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
  LEFT JOIN {{ source('core_data_models','dim_currency_planning')}} AS cp ON hc.currency = cp.currency_code
                                                             AND cp.date = TO_DATE(
        '{{ var("run_date") }}', 'YYYYMMDD'
      )
)

--get the commissionable and non commissionable rate for hotelnet commission
, final_commission_rate AS
(
  SELECT c.comm_pct_commissionable_rate
  , c.comm_pct_non_commissionable_rate
  FROM monthly_total_revenue AS r
  JOIN hotelnet_commission_rate AS c ON
       ((r.monthly_revenue_usd BETWEEN c.minimum_amount AND c.maximum_amount)
         OR
         (r.monthly_revenue_usd >= c.minimum_amount AND c.maximum_amount = 0))
)

--get the inquiry level data
, pr_payment_record AS
(
  SELECT pr.*
  , CASE WHEN pr.commission_percentage > 0 THEN 1
    ELSE 0 END AS commissionable_flag
  FROM {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr
  WHERE snapshot_date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
)

SELECT
  PR.RECORD_TYPE
  , PR.PAYMENT_RECORD_TYPE
  , PR.ACTION_CODE
  , PR.PAYMENT_RECORD_NUMBER
  , PR.BRAND_CODE
  , PR.PROPERTY_ID
  , PR.BOOKING_SOURCE
  , PR.PRIMARY_CONFIRMATION_NUMBER
  , PR.SECONDARY_CONFIRMATION_NUMBER
  , PR.CANCELLATION_NUMBER
  , PR.CANCELLATION_ORIGINATION_CODE
  , PR.CORPORATE_ID_NUMBER
  , PR.AGENCY_ID
  , PR.GUEST_LAST_NAME
  , PR.GUEST_FIRST_NAME
  , PR.PNR_NUMBER
  , PR.GNR_NUMBER
  , PR.GNR_SEQUENCE
  , PR.RECORD_STATUS_CODE
  , PR.RECORD_REASON_CODE
  , PR.ARRIVAL_DATE
  , PR.DEPARTURE_DATE
  , PR.BOOKING_DATE
  , PR.ROOM_TYPE
  , PR.NUMBER_OF_NIGHTS
  , PR.NUMBER_OF_ROOMS
  , PR.TOTAL_REVENUE
  , PR.GROSS_COMMISSION_DUE
  , PR.ADJUSTMENT_AMOUNT
  , PR.NET_COMMISSION_DUE
  , PR.COMMISSION_PERCENTAGE
  , PR.COMMISSION_FLAT_AMOUNT
  , PR.TRANSACTION_CURRENCY_CODE
  , PR.TOTAL_TAX_RECORDS
  , PR.TOTAL_TAX_AMOUNT
  , PR.RATE_PLAN_CODE
  , PR.PROMOTION_CODE
  , CASE WHEN PR.commissionable_flag = 1
      THEN c.comm_pct_commissionable_rate
     ELSE C.comm_pct_non_commissionable_rate
 END AS hotelnet_commission_percentage
  , PR.TOTAL_REVENUE * COALESCE(
     hotelnet_commission_percentage / 10000, 0
   ) AS expected_hotelnet_commission
  , NULL AS actual_hotelnet_commission
  , NULL AS tmc_paid_commission
  , NULL AS payment_currency_code
  , PR.SNAPSHOT_DATE
FROM pr_payment_record AS pr
LEFT JOIN final_commission_rate AS c
