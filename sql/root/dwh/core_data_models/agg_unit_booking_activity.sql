{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH fact_booking_activity_buckets as
(
SELECT
    date,
    bill_date
    line_item_id,
    item_type,
    guest_account_id,
    unit_id,
    booked_at,
    currency_code,
    inquiry_id,
    invoice_id,
    invoice_state,
    invoice_type,
    table_source,
    refund_state,
    charge_local,
    payment_local,
    created_at,
    updated_at,
    inq_itm_charge_local,
    charge_local_sum,
    case when trim(lower(flag)) like ('booked_rev%') then 'booked'
         when trim(lower(flag)) like ('cancelled_rev%') then 'cancelled'
         when trim(lower(flag)) like ('cancellation_rev%') then 'cancellation' end flag
FROM {{ref('fact_revenue_booking_activity')}}
),

currency as (
SELECT
  date,
  currency_code,
  us_exchange_rate
FROM {{ref('dim_currency')}}

UNION

SELECT
    dcp.date,
    dcp.currency_code,
    dcp.rolling_average_rate as us_exchange_rate
FROM {{ref('dim_currency_planning')}} dcp
LEFT JOIN {{ref('dim_currency')}} dc ON dcp.date=dc.date and dcp.currency_code=dc.currency_code
WHERE dc.date is null
),

fx_revenue as
(
 SELECT
    f.date,
    f.unit_id,
    f.currency_code,

    sum(case when f.table_source ='inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and f.flag = 'booked' then coalesce(f.charge_local,0) end) as str_booked,
    sum(case when f.table_source ='inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and f.flag = 'cancelled' then coalesce(f.charge_local,0) end) as str_cancelled,
    sum(case when f.table_source ='inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and f.flag = 'cancellation' then coalesce(f.charge_local,0) end) as str_cancellation,

    sum(case when ((f.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and f.flag = 'booked')
                 or (f.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and f.flag = 'booked')
                 or (f.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and f.flag = 'booked')) then coalesce(f.charge_local,0) end) as ltr_booked,
    sum(case when ((f.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and f.flag = 'cancelled')
                 or (f.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and f.flag = 'cancelled')
                 or (f.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and f.flag = 'cancelled')) then coalesce(f.charge_local,0) end) as ltr_cancelled,
    sum(case when ((f.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and f.flag = 'cancellation')
                 or (f.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and f.flag = 'cancellation')
                 or (f.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and f.flag = 'cancellation')) then coalesce(f.charge_local,0) end) as ltr_cancellation
 FROM fact_booking_activity_buckets f
 LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ref('dim_unit')}}) u ON u.id = f.unit_id
 LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type FROM {{ref('fact_inquiry')}}) i ON i.inquiry_id=f.inquiry_id and i.table_source=f.table_source
 GROUP BY 1, 2, 3
),

fx_financials as (
SELECT
  f.date,
  f.unit_id,
  f.currency_code,
  sum(nvl(f.str_booked,0)) as str_booked,
  sum(nvl(f.str_cancelled,0)) as str_cancelled,
  sum(nvl(f.str_cancellation,0)) as str_cancellation,
  sum(nvl(f.ltr_booked,0)) as ltr_booked,
  sum(nvl(f.ltr_cancelled,0)) as ltr_cancelled,
  sum(nvl(f.ltr_cancellation,0)) as ltr_cancellation,
  sum(nvl(f.str_booked,0) + nvl(f.ltr_booked,0)) as booked_rev,
  sum(nvl(f.str_cancelled,0) + nvl(f.ltr_cancelled,0)) as cancelled_rev,
  sum(nvl(f.str_cancellation,0) + nvl(f.ltr_cancellation,0)) as cancellation_rev,
  sum(nvl(f.str_booked,0) + nvl(f.ltr_booked,0) + nvl(f.str_cancelled,0)
      + nvl(f.ltr_cancelled,0) + nvl(f.str_cancellation,0) + nvl(f.ltr_cancellation,0)) as total_rev
FROM {{ref('dim_unit_calendar_daily')}} uc
LEFT JOIN (SELECT id, corporate_sales_booking, updated_at FROM prod_repl.flatbook.units) u ON u.id = uc.unit_id
LEFT JOIN fx_revenue f ON f.unit_id = uc.unit_id and to_date(f.date::date) = to_date(uc.date::date)
WHERE f.date is not null
GROUP BY 1, 2, 3
)

SELECT
  f.date,
  f.unit_id,
  (f.str_booked * coalesce(c.us_exchange_rate,1))  as str_booked,
  (f.str_cancelled * coalesce(c.us_exchange_rate,1)) as str_cancelled,
  (f.str_cancellation * coalesce(c.us_exchange_rate,1)) as str_cancellation,
  (f.ltr_booked * coalesce(c.us_exchange_rate,1)) as ltr_booked,
  (f.ltr_cancelled * coalesce(c.us_exchange_rate,1)) as ltr_cancelled,
  (f.ltr_cancellation * coalesce(c.us_exchange_rate,1)) as ltr_cancellation,
  (f.booked_rev * coalesce(c.us_exchange_rate,1)) as booked_rev,
  (f.cancelled_rev * coalesce(c.us_exchange_rate,1)) as cancelled_rev,
  (f.cancellation_rev * coalesce(c.us_exchange_rate,1)) as cancellation_rev,
  (f.total_rev * coalesce(c.us_exchange_rate,1)) as total_rev
FROM fx_financials f
LEFT JOIN currency c ON to_date(f.date::date) = to_date(c.date::date) and f.currency_code = c.currency_code