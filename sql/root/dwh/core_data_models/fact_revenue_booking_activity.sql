{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH types_of_inquiries as (
SELECT
    parent_inquiry_id,
    parent_inquiry_booked_at,
    parent_inquiry_checkin_dt,
    parent_inquiry_checkout_dt,
    inquiry_id,
    table_source,
    currency_code,
    booked_at,
    checkin_dt,
    checkout_dt,
    final_checkin_dt,
    final_checkout_dt,
    final_booked_at,
    inquiry_level,
    total_local,
    total_local_adj,
    state,
    event_detail,
    updated_at,
    cancelled_date,
    inq_unit_id,
    inq_city_id,
    inq_city,
    timezone,
    bill_date,
    line_item_id,
    item_type,
    invoice_type,
    refund_state,
    charge_local,
    f_rev_booked_at,
    f_rev_currency_code,
    f_rev_entry,
    f_rev_unit_id,
    booked_flag,
    stay_flag,
    active_or_cancel,
    event_flag,
    inquiry_flag,
    sum(nvl(charge_local,0)) over (partition by parent_inquiry_id, inquiry_id, table_source order by inquiry_level, bill_date) as charge_local_sum,
    row_number() over (partition by parent_inquiry_id, inquiry_id, table_source order by inquiry_level, bill_date) as rn
FROM {{ref('fact_booking_activity')}}
),

fact_revenue as
(
SELECT
  bill_date,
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
  updated_at
FROM {{ref('fact_revenue')}}
),

fx_financials as
(
-- booked_rev : original booking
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : original_booking' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'inquiries'

UNION ALL

-- booked_rev : extensions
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : extension' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('EXTN_AND_RELO','EXTENSION','SAME_INQ_EXT')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'inquiries'

UNION ALL

-- booked_rev : relocation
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : relocation' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('RELOCATION')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'inquiries'

UNION ALL

-- booked_rev : modification, unit_allocate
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : modification' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('MODIFICATION','UNIT_ALLOCATE')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'inquiries'

UNION ALL

-- cancelled_rev i.e. booked_rev until date of cancel, cancelled_rev after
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'cancelled_rev' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.active_or_cancel in ('CANCEL')
    and r.table_source = 'inquiries'


UNION ALL

-- cancellation_rev i.e. rev due to cancellation (eg: net of booking - refund + taxes + ..etc)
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'cancellation_rev' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.active_or_cancel in ('CANCEL')
    and r.table_source = 'inquiries'
    and r.bill_date::date >= i.cancelled_date::date
    and i.cancelled_date::date is not null
    and r.currency_code is not null

UNION ALL

-- booked_rev : original booking LTR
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : original_booking' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'lease_inquiries'

UNION ALL

-- booked_rev : extensions LTR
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : extension' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('EXTN_AND_RELO','EXTENSION','SAME_INQ_EXT')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'lease_inquiries'

UNION ALL

-- booked_rev : relocation LTR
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : relocation' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('RELOCATION')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'lease_inquiries'

UNION ALL

-- booked_rev : modification, unit_allocate LTR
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'booked_rev : modification' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.event_flag in ('MODIFICATION','UNIT_ALLOCATE')
    and i.active_or_cancel in ('ACTIVE')
    and r.table_source = 'lease_inquiries'

UNION ALL

-- cancelled_rev LTR i.e. booked_rev until date of cancel, cancelled_rev after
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'cancelled_rev' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.active_or_cancel in ('CANCEL')
    and r.table_source = 'lease_inquiries'


UNION ALL

-- cancellation_rev LTR i.e. rev due to cancellation (eg: net of booking - refund + taxes + ..etc)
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
  i.charge_local as inq_itm_charge_local,
  i.charge_local_sum,
  'cancellation_rev' as flag
FROM fact_revenue r
LEFT JOIN (SELECT * FROM types_of_inquiries WHERE rn = 1) i ON r.inquiry_id = i.inquiry_id and r.line_item_id = i.line_item_id
WHERE 1=1
    and i.active_or_cancel in ('CANCEL')
    and r.table_source = 'lease_inquiries'
    and r.bill_date::date >= i.cancelled_date::date
    and i.cancelled_date::date is not null
    and r.currency_code is not null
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
 f.inq_itm_charge_local,
 f.charge_local_sum,
 f.flag
FROM (SELECT * FROM {{ref('dim_date')}}) d
JOIN fx_financials f ON d.date::date = f.bill_date::date
