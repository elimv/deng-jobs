{{
    config(
        materialized="table",
        tags=["revenue_dashboard"]
    )
}}

--gives modified live date for when bookable at dates are dates that are on internal hold or not 'bookable'
WITH min_bookable_date_unit AS
(SELECT
  UNIT_ID
  , MIN(DATE) AS LIVE_DATE_MODIFIED
  FROM
    {{source('core_data_models', 'agg_unit_economics_daily')}} AS ED
  WHERE
     UPPER(date_status) IN ('BOOKED', 'AVAILABLE')
  GROUP BY 1
)

--identifies the units with bookable dates that are on internal hold
, unavailable_live_date AS
(SELECT
    unit_id
    , date
    , DATE(bookable_at) AS bookable_at
    , date_status
  FROM
    {{source('core_data_models', 'dim_unit')}} AS du
  INNER JOIN
    {{source('core_data_models', 'agg_unit_economics_daily')}} AS ED
    ON DU.ID = ED.UNIT_ID AND DATE(du.bookable_at) = ed.date
  WHERE
     UPPER(date_status) NOT IN ('BOOKED', 'AVAILABLE')
)

, building_data AS
(SELECT
  unit_id
  , building_ref
  , CASE WHEN rate IS NULL THEN 1 ELSE RATE END AS RATE
  , CASE WHEN base_currency IS NULL THEN 'USD' ELSE base_currency END AS base_currency
  , hotel_flag
  , CASE
    WHEN TO_CHAR(hotel_flag) = '1' THEN 'Hotel' ELSE TO_CHAR(bedroom_count)
  END AS bedroom_count
  , CASE
    WHEN
      TO_CHAR(hotel_flag) = '1' THEN 'Hotel'
    WHEN TO_CHAR(bedroom_count) >= '4' THEN '4+' ELSE TO_CHAR(bedroom_count)
  END AS bed_count_segments
  , DATE_TRUNC(
    'month'
, MIN(
       CASE
      WHEN
        unit_id IN (SELECT unit_id FROM unavailable_live_date) THEN live_date_modified
      ELSE bookable_at
       END
     )
  ) AS live_month
  FROM
     (SELECT
        du.id AS unit_id
        , du.building_ref
        , du.bedroom_count
        , er.rate
        , er.base AS base_currency
        , du.bookable_at
        , LIVE_DATE_MODIFIED
        , MAX(CASE WHEN du.hotel_product = 'TRUE' THEN 1 ELSE 0 END) AS hotel_flag
       FROM
        {{source('core_data_models', 'dim_unit')}} AS du
      LEFT JOIN
           {{source('flatbook','cities')}} AS cc
         ON du.city = cc.NAME
      INNER JOIN
           min_bookable_date_unit AS mbu
           ON
             du.id = mbu.unit_id
      LEFT JOIN
           (SELECT
        *
        FROM
          -- ONLY ONE ROW PER ID
          {{source('flatbook','currency_exchange_rates')}}
        WHERE TARGET = 'USD' AND DATE = CURRENT_DATE - 1
        ORDER BY DATE DESC) AS ER
           ON cc.CURRENCY = ER.BASE
      GROUP BY 1, 2, 3, 4, 5, 6, 7
    )
  GROUP BY 1, 2, 3, 4, 5, 6, 7
)

, variants AS
(
  SELECT
     bd.building_ref
    , month_start_date
    , month_number
    , currency_code
    , bd.bedroom_count
    , bd.bed_count_segments
    , bd.live_month
    , rate
    , COUNT(DISTINCT uw.unit_id) AS total_units
    , SUM(FORECASTED_BOOKABLE_DAYS) AS bookable_days
    , DIV0(SUM(forecasted_revenue), RATE) AS csr_revenue
    , SUM(forecasted_booked_days) AS csr_nights
    , DIV0(csr_revenue, csr_nights) AS csr_adr
    , DIV0(csr_nights, bookable_days) AS csr_or
    , DIV0(csr_revenue, bookable_days) AS csr_revpar
    , DIV0(SUM(decovid_deseasonalized_ramped_revenue), RATE) AS deseas_ramp_revenue
    , SUM(forecasted_booked_days) AS deseas_ramp_nights
    , DIV0(deseas_ramp_revenue, deseas_ramp_nights) AS deseas_ramp_adr
    , DIV0(deseas_ramp_nights, bookable_days) AS deseas_ramp_or
    , DIV0(deseas_ramp_revenue, bookable_days) AS deseas_ramp_revpar
    , DIV0(SUM(covid_impacted_seasonalized_deramped_revenue), RATE) AS seas_deramp_revenue
    , SUM(deramped_forecasted_booked_days) AS seas_deramp_nights
    , DIV0(seas_deramp_revenue, seas_deramp_nights) AS seas_deramp_adr
    , DIV0(seas_deramp_nights, bookable_days) AS seas_deramp_or
    , DIV0(seas_deramp_revenue, bookable_days) AS seas_deramp_revpar
  FROM
    {{source('core_data_models', 'agg_unit_forecasted_cashflows_monthly')}} AS uw
  LEFT JOIN
    building_data AS bd
    ON
      uw.unit_id = bd.unit_id
  GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
  ORDER BY 2
)

, mature AS
(
  SELECT
    bd.building_ref
    , month_start_date
    , month_number
    , currency_code
    , bd.bedroom_count
    , bd.bed_count_segments
    , bd.live_month
    , rate
    , DIV0(SUM(forecasted_mature_revenue), rate) AS deseas_deramp_revenue
    , SUM(forecasted_mature_booked_nights) AS deseas_deramp_nights
    , SUM(forecasted_bookable_days) AS deseas_deramp_bookable_days
    , DIV0(deseas_deramp_revenue, deseas_deramp_nights) AS deseas_deramp_adr
    , DIV0(deseas_deramp_nights, deseas_deramp_bookable_days) AS deseas_deramp_or
    , DIV0(deseas_deramp_revenue, deseas_deramp_bookable_days) AS deseas_deramp_revpar
  FROM
    (
      SELECT
         unit_id
        , month_start_date
        , month_number
        , currency_code
        , forecasted_mature_revenue
        , forecasted_mature_average_daily_rate
        , forecasted_mature_revpar
        , forecasted_mature_occupancy_rate
        , DIV0(
           forecasted_mature_revenue, forecasted_mature_average_daily_rate
        ) AS forecasted_mature_booked_nights
        , forecasted_bookable_days
      FROM
             {{source("core_data_models","v_agg_unit_forecasted_cashflows_with_mature_performance_monthly")}}
    ) AS m
  LEFT JOIN
    building_data AS bd
    ON
      m.unit_id = bd.unit_id
  GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
)


SELECT
  building_ref
  ,month_start_date
  ,month_number
  ,bedroom_count
  ,bed_count_segments
  ,live_month
  ,currency_code
  ,rate
  ,total_units
  ,bookable_days
  ,csr_revenue
  ,csr_nights
  ,csr_adr
  ,csr_or
  ,csr_revpar
  ,deseas_ramp_revenue
  ,deseas_ramp_nights
  ,deseas_ramp_adr
  ,deseas_ramp_or
  ,deseas_ramp_revpar
  ,seas_deramp_revenue
  ,seas_deramp_nights
  ,seas_deramp_adr
  ,seas_deramp_or
  ,seas_deramp_revpar
  ,deseas_deramp_revenue
  ,deseas_deramp_nights
  ,deseas_deramp_bookable_days
  ,deseas_deramp_adr
  ,deseas_deramp_or
  ,deseas_deramp_revpar
  , LAG(
    bookable_days, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS bookable_days_lm
  , LAG(
    csr_nights, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS csr_nights_lm
  , LAG(
    CSR_revenue, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS CSR_revenue_lm
  , LAG(
    deseas_ramp_nights, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS deseas_ramp_nights_lm
  , LAG(
    deseas_ramp_revenue, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS deseas_ramp_revenue_lm
  , LAG(
    seas_deramp_nights, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS seas_deramp_nights_lm
  , LAG(
    seas_deramp_revenue, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS seas_deramp_revenue_lm
  , LAG(
    month_start_date, 1
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS month_start_date_lm

  , LAG(
    bookable_days, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS bookable_days_lm2
  , LAG(
    csr_nights, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS csr_nights_lm2
  , LAG(
    CSR_revenue, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS CSR_revenue_lm2
  , LAG(
    deseas_ramp_nights, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS deseas_ramp_nights_lm2
  , LAG(
    deseas_ramp_revenue, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS deseas_ramp_revenue_lm2
  , LAG(
    seas_deramp_nights, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS seas_deramp_nights_lm2
  , LAG(
    seas_deramp_revenue, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS seas_deramp_revenue_lm2
  , LAG(
    month_start_date, 2
  ) OVER (
    PARTITION BY building_ref, bedroom_count, live_month ORDER BY month_number ASC
  ) AS month_start_date_lm2

  , LAG(
     bookable_days, 3
   ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS bookable_days_lm3
  , LAG(
    csr_nights, 3
  ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS csr_nights_lm3
  , LAG(
    CSR_revenue, 3
  ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS CSR_revenue_lm3
  , LAG(
    deseas_ramp_nights, 3
  ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS deseas_ramp_nights_lm3
  , LAG(
    deseas_ramp_revenue, 3
  ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS deseas_ramp_revenue_lm3
  , LAG(
    seas_deramp_nights, 3
  ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS seas_deramp_nights_lm3
  , LAG(
    seas_deramp_revenue, 3
  ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS seas_deramp_revenue_lm3
  , LAG(
    month_start_date, 3
  ) OVER (
    PARTITION BY v.building_ref, v.bedroom_count, live_month ORDER BY v.month_number ASC
  ) AS month_start_date_lm3

FROM
  variants AS v
INNER JOIN
  mature AS m
  USING
     (
    building_ref
, month_start_date
, month_number
, bedroom_count
, bed_count_segments
, live_month
, currency_code
, rate
  )
