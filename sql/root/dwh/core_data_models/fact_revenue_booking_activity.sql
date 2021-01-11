{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH inquiries_booking_activity as (
SELECT *,
    sum(nvl(charge_local,0)) over (partition by parent_inquiry_id, inquiry_id, table_source order by inquiry_level, bill_date) as charge_local_sum,
    row_number() over (partition by parent_inquiry_id, inquiry_id, table_source order by inquiry_level, bill_date) as rn
FROM {{ref('fact_booking_activity')}}
),

fact_revenue as
(
SELECT *
FROM {{ref('fact_revenue')}}
),

revenue_by_booking_activity as
(
SELECT
  r.bill_date,
  r.line_item_id,
  r.item_type,
  r.guest_account_id,
  r.unit_id,
  r.booked_at,
  r.currency_code,
  r.inquiry_id,
  r.invoice_id,
  r.invoice_state,
  r.invoice_type,
  r.table_source,
  r.refund_state,
  r.charge_local,
  r.payment_local,
  r.created_at,
  r.updated_at,
  r.payment_plan_present,
  i.cancelled_date,
  r.booked_at::date as booked_date,
  i.parent_inquiry_id,
  i.charge_local_sum,
  i.rn as inq_level,
  i.booked_flag,
  i.stay_flag,
  i.active_or_cancel,
  i.is_cancelled,
  i.event_flag,
  i.inquiry_flag,
  i.is_relocation,
  i.is_modified,
  i.booked_days,
  min(r.booked_at) over (partition by i.parent_inquiry_id, r.table_source order by i.rn) as min_booked_at,
  (max(i.cancelled_date) over (partition by i.parent_inquiry_id, r.table_source order by i.rn))::date as max_cancelled_date
FROM fact_revenue r
LEFT JOIN inquiries_booking_activity i ON r.inquiry_id = i.inquiry_id and r.table_source = i.table_source and r.line_item_id = i.line_item_id
  and r.bill_date = i.bill_date and r.booked_at = i.f_rev_booked_at and r.unit_id = i.f_rev_unit_id and r.charge_local = i.charge_local
  and r.currency_code = i.f_rev_currency_code
),

fx_financials as
(
-- booked_rev : original booking
SELECT *,
   min_booked_at::date as activity_dt,
  'booked_rev : original_booking' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING','INITIAL_INQ_NO_REVENUE')
    and is_cancelled = 'N'
    and is_modified = 'N'
    and table_source = 'inquiries'

-- booked_rev : extensions
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : extension' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('EXTENSION','SAME_INQ_EXT','SAME_INQ-UNIT_EXT','SAME_INQ-DIFF_UNIT_EXT')
    and is_cancelled = 'N'
    and table_source = 'inquiries'

-- booked_rev : relocation
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : relocation' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('RELOCATION','EXTN_AND_RELO')
    and is_cancelled = 'N'
    and table_source = 'inquiries'

-- booked_rev : relocation
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : modification relocation' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('MODIFICATION','UNIT_ALLOCATE')
    and is_relocation = 'Y'
    and is_cancelled = 'N'
    and table_source = 'inquiries'

-- booked_rev : modification, unit_allocate
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : relocation modification' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('MODIFICATION','UNIT_ALLOCATE')
    and is_relocation = 'N'
    and is_cancelled = 'N'
    and table_source = 'inquiries'

-- booked_rev : original booking -- modified
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : modified original' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING','INITIAL_INQ_NO_REVENUE')
    and is_cancelled = 'N'
    and is_modified = 'Y'
    and table_source = 'inquiries'

-- booked_rev : cancellation
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : cancellation original' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and is_cancelled = 'Y'
    and is_modified = 'Y'
    and table_source = 'inquiries'
    and event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING','INITIAL_INQ_NO_REVENUE')
    and bill_date::date <= max_cancelled_date

-- booked_rev : cancellation
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : cancellation modification' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and is_cancelled = 'Y'
    and is_modified = 'Y'
    and table_source = 'inquiries'
    and event_flag not in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING','INITIAL_INQ_NO_REVENUE')
    and bill_date::date <= max_cancelled_date

-- booked_rev : cancellation
UNION ALL
SELECT *,
   booked_at::date as activity_dt,
  'booked_rev : cancellation' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and is_cancelled = 'Y'
    and is_modified = 'N'
    and table_source = 'inquiries'
    and bill_date::date <= max_cancelled_date

-- cancellation_rev i.e. booked_rev until date of cancel, cancelled_rev after; cancellation_rev is after cancellation_date
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'cancellation_rev' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and is_cancelled = 'Y'
    and table_source = 'inquiries'
    and bill_date::date > max_cancelled_date

-- booked_rev unmapped after LEFT join i.e. fact_revenue unmapped to booking / inquiry activities
-- P.S. D-Eng assumed this as "booked_rev"; check line_item_id, item_type for details
UNION ALL
SELECT *,
   bill_date::date as activity_dt,
  'booked_rev : miscellaneous' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag is null

-- booked_rev : LTR
UNION ALL
SELECT *,
   booked_at::date as activity_dt,
  'booked_rev : LTR booking ' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and table_source = 'lease_inquiries'
)

SELECT
 case when flag in ('booked_rev : original_booking') then f.booked_at::date
            else f.activity_dt::date end as date,
 f.bill_date,
 f.line_item_id,
 f.item_type,
 f.guest_account_id,
 f.unit_id,
 f.booked_at,
 f.currency_code,
 f.inquiry_id,
 f.payment_plan_present,
 f.invoice_id,
 f.invoice_state,
 f.invoice_type,
 f.table_source,
 f.refund_state,
 f.charge_local,
 f.payment_local,
 f.created_at,
 f.updated_at,
 f.cancelled_date::date as cancelled_date,
 f.booked_at::date as booked_date,
 f.parent_inquiry_id,
 f.charge_local_sum,
 f.max_cancelled_date::date as cancelled_date_final,
 f.min_booked_at::date as booked_date_min,
 f.booked_days,
 f.inq_level,
 f.is_cancelled,
 f.activity_dt::date as activity_dt,
 f.flag
FROM (SELECT * FROM {{ref('dim_date')}}) d
JOIN fx_financials f ON d.date::date = f.activity_dt::date
WHERE f.table_source = 'inquiries'

UNION

SELECT
 d.date::date as date,
 f.bill_date,
 f.line_item_id,
 f.item_type,
 f.guest_account_id,
 f.unit_id,
 f.booked_at,
 f.currency_code,
 f.inquiry_id,
 f.payment_plan_present,
 f.invoice_id,
 f.invoice_state,
 f.invoice_type,
 f.table_source,
 f.refund_state,
 f.charge_local,
 f.payment_local,
 f.created_at,
 f.updated_at,
 f.cancelled_date::date as cancelled_date,
 f.booked_at::date as booked_date,
 f.parent_inquiry_id,
 f.charge_local_sum,
 f.max_cancelled_date::date as cancelled_date_final,
 f.min_booked_at::date as booked_date_min,
 f.booked_days,
 f.inq_level,
 f.is_cancelled,
 f.activity_dt::date as activity_dt,
 f.flag
FROM (SELECT * FROM {{ref('dim_date')}}) d
JOIN fx_financials f ON d.date::date = f.activity_dt::date
WHERE f.table_source = 'lease_inquiries'
-- ORDER BY parent_inquiry_id desc, inq_level asc, bill_date asc