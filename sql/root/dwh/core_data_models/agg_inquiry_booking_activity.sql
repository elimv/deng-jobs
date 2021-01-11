{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH fact_booking_activity_buckets as
(
SELECT f.*,
    case when trim(lower(f.item_type)) in ('channel commission','channel transaction fee (long term)', 'channel transaction fee', 'channel_commission_adjustment') then 0
         else nvl(f.charge_local,0) end charge_local_abs,
    case when trim(lower(f.flag)) like ('booked_rev%') then 'booked'
         when trim(lower(f.flag)) like ('%cancellation%') then 'cancellation' end flag_d,
     i.rental_site_id,
     i.rental_site_name,
     i.length_of_stay
     ,i.days_before_arrival
FROM {{ref('fact_revenue_booking_activity')}} f
LEFT JOIN {{ref('fact_inquiry_stage')}} i ON f.inquiry_id = i.inquiry_id and f.table_source = i.table_source
WHERE 1=1
    and f.item_type != 'Combined'
    and f.item_type not ilike '%tax%'
    and f.item_type not in ('VAT','GST','City','Exempt','County','State','HST','PST','Security Deposits','security deposit')
    and f.invoice_type not ilike 'tax%'
    and i.inquiry_type not in ('EmployeeInquiry', 'PartnerInquiry')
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

-- to get cancelled revenue
cancelled_inquiries as
(
SELECT *,
  sum(case when bill_date::date <= cancelled_date_final::date then charge_local_abs else 0 end) over (partition by parent_inquiry_id, table_source) as charge_local_cancel_filtered,
  sum(charge_local_abs) over (partition by parent_inquiry_id, table_source) as charge_local_abs_sum,
  row_number() over (partition by parent_inquiry_id, table_source order by inq_level desc, updated_at desc, bill_date desc) as rn
FROM fact_booking_activity_buckets
WHERE cancelled_date_final is not null and is_cancelled = 'Y'
),

cancelled_unit_rev as
(
SELECT
    ci.inquiry_id,
    ci.parent_inquiry_id,
    ci.table_source,
    ci.booked_at::date as booked_date,
    ci.cancelled_date_final as cancelled_date,
    ci.unit_id,
    ci.rental_site_id,
    ci.rental_site_name,
    ci.charge_local_cancel_filtered * coalesce(c.us_exchange_rate,1) as charges_curr_adj,
    ci.length_of_stay
    ,ci.days_before_arrival
    ,ci.booked_days
    ,ci.flag
FROM cancelled_inquiries ci
LEFT JOIN currency c ON to_date(ci.cancelled_date_final::date) = to_date(c.date::date) and ci.currency_code = c.currency_code
WHERE rn = 1
),

cancelled_unit_str_ltr as
(
SELECT
  c.cancelled_date::date as canc_date,
  c.unit_id,
  c.rental_site_id,
  c.rental_site_name,
  c.inquiry_id,
  c.parent_inquiry_id,
  c.table_source,
  c.booked_date,
  c.length_of_stay,
  c.days_before_arrival,
  c.booked_days,
  c.flag,
  case when c.table_source ='inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' then c.charges_curr_adj else 0 end str_cancelled,
  case when ((c.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE )
                 or (c.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE )
                 or (c.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE))) then c.charges_curr_adj else 0 end ltr_cancelled
FROM cancelled_unit_rev c
LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ref('dim_unit')}}) u ON u.id = c.unit_id
LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type, payment_plan_present FROM {{ref('fact_inquiry_stage')}}) i ON i.inquiry_id=c.inquiry_id and i.table_source=c.table_source
),

-- to derive cancellation revenue
cancellation_inquiries as
(
SELECT *,
  case when bill_date::date <= cancelled_date_final::date then sum(charge_local_abs) over (partition by parent_inquiry_id, table_source) else 0 end charge_local_cancel_filtered,
  case when bill_date::date > cancelled_date_final::date then sum(charge_local_abs) over (partition by parent_inquiry_id, table_source) else 0 end charge_local_after_cancel,
  sum(charge_local_abs) over (partition by parent_inquiry_id, table_source) as charge_local_abs_sum,
  row_number() over (partition by parent_inquiry_id, table_source order by inq_level desc, updated_at desc, bill_date desc) as rn
FROM fact_booking_activity_buckets
WHERE flag_d in ('cancellation')
),

cancellation_unit_rev as
(
SELECT
    ci.inquiry_id,
    ci.parent_inquiry_id,
    ci.table_source,
    ci.booked_at::date as booked_date,
    ci.booked_date_min,
    ci.cancelled_date_final as cancelled_date,
    ci.unit_id,
    ci.rental_site_id,
    ci.rental_site_name,
    (coalesce(ci.charge_local_cancel_filtered,0) + coalesce(ci.charge_local_after_cancel,0))
        * coalesce(c.us_exchange_rate,1) as charges_curr_adj,
    ci.length_of_stay
    ,ci.days_before_arrival
    ,ci.booked_days
    ,ci.flag
FROM cancellation_inquiries ci
LEFT JOIN currency c ON to_date(ci.cancelled_date_final::date) = to_date(c.date::date) and ci.currency_code = c.currency_code
WHERE rn = 1
),

cancellation_unit_str_ltr as
(
SELECT
  c.cancelled_date::date as cancln_date,
  c.unit_id,
  c.rental_site_id,
  c.rental_site_name,
  c.inquiry_id,
  c.parent_inquiry_id,
  c.table_source,
  c.booked_date,
  c.booked_date_min,
  c.length_of_stay,
  c.days_before_arrival,
  c.booked_days,
  c.flag,
  case when c.table_source ='inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' then c.charges_curr_adj else 0 end str_cancelled,
  case when ((c.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE )
                 or (c.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE )
                 or (c.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE))) then c.charges_curr_adj else 0 end ltr_cancelled
FROM cancellation_unit_rev c
LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ref('dim_unit')}}) u ON u.id = c.unit_id
LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type, payment_plan_present FROM {{ref('fact_inquiry_stage')}}) i ON i.inquiry_id=c.inquiry_id and i.table_source=c.table_source
),

--booked revenue cte
fx_revenue as
(
 SELECT
    f.date,
    f.unit_id,
    f.inquiry_id,
    f.parent_inquiry_id,
    f.table_source,
    f.length_of_stay,
    f.days_before_arrival,
    f.booked_days,
    f.flag,
    f.currency_code,

    sum(case when f.table_source ='inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and f.flag_d = 'booked' then coalesce(f.charge_local_abs,0) end) as str_booked,
    0 as str_cancelled,
    0 as str_cancellation,

    sum(case when ((f.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and f.flag_d = 'booked')
                 or (f.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and f.flag_d = 'booked')
                 or (f.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and f.flag_d = 'booked')) then coalesce(f.charge_local_abs,0) end) as ltr_booked,
    0 as ltr_cancelled,
    0 as ltr_cancellation
 FROM fact_booking_activity_buckets f
 LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ref('dim_unit')}}) u ON u.id = f.unit_id
 LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type, payment_plan_present FROM {{ref('fact_inquiry_stage')}}) i ON i.inquiry_id=f.inquiry_id and i.table_source=f.table_source
 GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
),

fx_financials as (
SELECT
  f.date,
  f.unit_id,
  f.inquiry_id,
  f.parent_inquiry_id,
  f.table_source,
  f.length_of_stay,
  f.days_before_arrival,
  f.booked_days,
  f.flag,
  f.currency_code,
  sum(nvl(f.str_booked,0)) as str_booked,
  0 as str_cancelled,
  0 as str_cancellation,
  sum(nvl(f.ltr_booked,0)) as ltr_booked,
  0 as ltr_cancelled,
  0 as ltr_cancellation,
  sum(nvl(f.str_booked,0) + nvl(f.ltr_booked,0)) as booked_rev,
  0 as cancelled_rev,
  0 as cancellation_rev,
  sum(nvl(f.str_booked,0) + nvl(f.ltr_booked,0)) as total_rev
FROM {{ref('dim_unit_calendar_daily')}} uc
LEFT JOIN (SELECT id, corporate_sales_booking, updated_at FROM {{source('flatbook','units')}}) u ON u.id = uc.unit_id
LEFT JOIN fx_revenue f ON f.unit_id = uc.unit_id and to_date(f.date::date) = to_date(uc.date::date)
WHERE f.date is not null
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
),

agg_revenue as
(
-- booked_rev
SELECT
  f.date                                                  as date,
  f.unit_id                                               as unit_id,
  f.inquiry_id                                            as inquiry_id,
  f.parent_inquiry_id                                     as parent_inquiry_id,
  f.table_source                                          as table_source,
  f.length_of_stay                                        as length_of_stay,
  f.days_before_arrival                                   as days_before_arrival,
  f.booked_days                                           as booked_days,
  f.flag                                                  as flag,
  nvl((f.str_booked * coalesce(c.us_exchange_rate,1)),0)  as str_booked,
  0                                                       as str_cancelled,
  0                                                       as str_cancellation,
  nvl((f.ltr_booked * coalesce(c.us_exchange_rate,1)),0)  as ltr_booked,
  0                                                       as ltr_cancelled,
  0                                                       as ltr_cancellation,
  nvl((f.booked_rev * coalesce(c.us_exchange_rate,1)),0)  as booked_rev,
  0                                                       as cancelled_rev,
  0                                                       as cancellation_rev,
  nvl((f.total_rev * coalesce(c.us_exchange_rate,1)),0)   as total_rev
FROM fx_financials f
LEFT JOIN currency c ON to_date(f.date::date) = to_date(c.date::date) and f.currency_code = c.currency_code

UNION ALL -- cancelled_rev

SELECT
  u.canc_date                                     as date,
  u.unit_id                                       as unit_id,
  u.inquiry_id                                    as inquiry_id,
  u.parent_inquiry_id                             as parent_inquiry_id,
  u.table_source                                  as table_source,
  u.length_of_stay                                as length_of_stay,
  u.days_before_arrival                           as days_before_arrival,
  u.booked_days                                   as booked_days,
  u.flag                                          as flag,
  0                                               as str_booked,
  nvl(u.str_cancelled,0)                          as str_cancelled,
  0                                               as str_cancellation,
  0                                               as ltr_booked,
  nvl(u.ltr_cancelled,0)                          as ltr_cancelled,
  0                                               as ltr_cancellation,
  0                                               as booked_rev,
  nvl(u.str_cancelled,0) + nvl(u.ltr_cancelled,0) as cancelled_rev,
  0                                               as cancellation_rev,
  nvl(u.str_cancelled,0) + nvl(u.ltr_cancelled,0) as total_rev
FROM cancelled_unit_str_ltr u

UNION ALL -- cancellation_rev

SELECT
  u.cancln_date                                   as date,
  u.unit_id                                       as unit_id,
  u.inquiry_id                                    as inquiry_id,
  u.parent_inquiry_id                             as parent_inquiry_id,
  u.table_source                                  as table_source,
  u.length_of_stay                                as length_of_stay,
  u.days_before_arrival                           as days_before_arrival,
  u.booked_days                                   as booked_days,
  u.flag                                          as flag,
  0                                               as str_booked,
  0                                               as str_cancelled,
  nvl(u.str_cancelled,0)                          as str_cancellation,
  0                                               as ltr_booked,
  0                                               as ltr_cancelled,
  nvl(u.ltr_cancelled,0)                          as ltr_cancellation,
  0                                               as booked_rev,
  0                                               as cancelled_rev,
  nvl(u.str_cancelled,0) + nvl(u.ltr_cancelled,0) as cancellation_rev,
  nvl(u.str_cancelled,0) + nvl(u.ltr_cancelled,0) as total_rev
FROM cancellation_unit_str_ltr u
)

SELECT
  date,
  unit_id,
  inquiry_id,
  parent_inquiry_id,
  table_source,
  length_of_stay,
  days_before_arrival,
  booked_days,
  sum(str_booked) as str_booked,
  sum(str_cancelled) as str_cancelled,
  sum(str_cancellation) as str_cancellation,
  sum(ltr_booked) as ltr_booked,
  sum(ltr_cancelled) as ltr_cancelled,
  sum(ltr_cancellation) as ltr_cancellation,
  sum(booked_rev) as booked_rev,
  sum(cancelled_rev) as cancelled_rev,
  sum(cancellation_rev) as cancellation_rev
  ,substring(flag, charindex(':',flag,1)+1, length(flag)) as inquiry_details
FROM agg_revenue
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 18