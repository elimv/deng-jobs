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
  i.cancelled_date::date as cancelled_date,
  i.final_booked_at::date as booked_date,
  i.parent_inquiry_id,
  i.charge_local_sum,
  i.rn as inq_level,
  i.booked_flag,
  i.stay_flag,
  i.active_or_cancel,
  i.event_flag,
  i.inquiry_flag
FROM fact_revenue r
LEFT JOIN inquiries_booking_activity i ON r.inquiry_id = i.inquiry_id and r.table_source = i.table_source and r.line_item_id = i.line_item_id
  and r.bill_date = i.bill_date and r.booked_at = i.f_rev_booked_at and r.unit_id = i.f_rev_unit_id and r.charge_local = i.charge_local
  and r.currency_code = i.f_rev_currency_code
),

fx_financials as
(
-- booked_rev : original booking
SELECT *,
  'booked_rev : original_booking' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING')
    and active_or_cancel in ('ACTIVE')
    and table_source = 'inquiries'

UNION ALL

-- booked_rev : extensions
SELECT *,
  'booked_rev : extension' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('EXTN_AND_RELO','EXTENSION','SAME_INQ_EXT')
    and active_or_cancel in ('ACTIVE')
    and table_source = 'inquiries'

UNION ALL

-- booked_rev : relocation
SELECT *,
  'booked_rev : relocation' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('RELOCATION')
    and active_or_cancel in ('ACTIVE')
    and table_source = 'inquiries'

UNION ALL

-- booked_rev : modification, unit_allocate
SELECT *,
  'booked_rev : modification' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and event_flag in ('MODIFICATION','UNIT_ALLOCATE')
    and active_or_cancel in ('ACTIVE')
    and table_source = 'inquiries'

UNION ALL

-- cancelled_rev i.e. booked_rev until date of cancel, cancelled_rev after
SELECT *,
  'cancelled_rev' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and active_or_cancel in ('CANCEL')
    and table_source = 'inquiries'

UNION ALL

-- booked_rev unmapped after LEFT join i.e. fact_revenue unmapped to booking / inquiry activities
-- P.S. D-Eng assumed this as "booked_rev"; check line_item_id, item_type for details
SELECT *,
  'booked_rev : miscellaneous' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and inquiry_flag is null


UNION ALL

-- cancellation_rev i.e. rev due to cancellation (eg: net of booking - refund + taxes + ..etc)
SELECT *,
  'cancellation_rev' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and active_or_cancel in ('CANCEL')
    and table_source = 'inquiries'
    and bill_date::date >= cancelled_date::date
    and cancelled_date::date is not null


UNION ALL

-- booked_rev : LTR
SELECT *,
  'booked_rev : LTR booking ' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and table_source = 'lease_inquiries'
    and inquiry_flag is not null

UNION ALL

-- cancellation_rev LTR i.e. rev due to cancellation (eg: net of booking - refund + taxes + ..etc)
SELECT *,
  'cancellation_rev : LTR ' as flag
FROM revenue_by_booking_activity
WHERE 1=1
    and active_or_cancel in ('CANCEL')
    and table_source = 'lease_inquiries'
    and bill_date::date >= cancelled_date::date
    and cancelled_date::date is not null
)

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
 f.invoice_id,
 f.invoice_state,
 f.invoice_type,
 f.table_source,
 f.refund_state,
 f.charge_local,
 f.payment_local,
 f.created_at,
 f.updated_at,
 f.cancelled_date,
 f.booked_date,
 f.parent_inquiry_id,
 f.charge_local_sum,
 f.inq_level,
-- f.inquiry_flag,
 f.flag
FROM (SELECT * FROM {{ref('dim_date')}}) d
JOIN fx_financials f ON d.date::date = f.bill_date::date
