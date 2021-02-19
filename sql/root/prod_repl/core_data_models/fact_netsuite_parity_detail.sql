{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

-- get inquiry attributes
-- unique inquiries
with fact_booking_activity as (
SELECT
    parent_inquiry_id,
    inquiry_id,
    table_source,
    state,
    checkin_dt as src_checkin_dt,
    checkout_dt as src_checkout_dt,
    final_checkin_dt as checkin_dt,
    final_checkout_dt as checkout_dt,
    booked_days,
    length_of_stay,
    days_before_arrival,
    timezone,
    inquiry_level,
    row_number() over (partition by parent_inquiry_id, inquiry_id, table_source order by inquiry_level asc, updated_at asc) as rn
FROM {{ref('fact_booking_activity')}}
--prod_repl.core_data_models.fact_booking_activity
),

-- get fact_revenue columns for above inquiries
fact_revenue_booking_activity as (
SELECT
    r.date,
    r.activity_dt,
    r.bill_date,
    r.unit_id,
    r.inquiry_id,
    r.charge_local,
    r.currency_code,
    r.booked_date_min as booked_date,
    r.cancelled_date_final as cancelled_date,
    r.parent_inquiry_id,
    r.table_source,
    b.state,
    b.checkin_dt,
    b.checkout_dt,
    b.booked_days,
    b.length_of_stay,
    b.days_before_arrival,
    r.flag
FROM {{ref('fact_revenue_booking_activity')}} r
--prod_repl.core_data_models.fact_revenue_booking_activity
LEFT JOIN fact_booking_activity b
    ON r.inquiry_id = b.inquiry_id and
        r.parent_inquiry_id = b.parent_inquiry_id and
        r.table_source = b.table_source
WHERE b.rn = 1
),

-- inquiry revenue by booking_activity from BEN?
revenue_by_activity as (
SELECT
    date,
    parent_inquiry_id,
    table_source,
    inquiry_id,
    unit_id,
    currency_code,
    round(sum(charge_local),4) as charge_local,
    checkin_dt as cdm_checkin_dt,
    checkout_dt as cdm_checkout_dt,
    state,
    booked_days,
    length_of_stay,
    days_before_arrival,
    flag
FROM fact_revenue_booking_activity
GROUP BY 1,2,3,4,5,6,8,9,10,11,12,13,14
),

-- netsuite invoice
invoice_transactions as (
SELECT
    inquiry_id,
    round(sum(ns_total),4) as ns_total,
    currency_code,
    create_dt as invoice_dt,
    update_dt as update_dt,
    case when create_dt = update_dt then 'N' else 'Y' end invoice_updated
FROM {{source('netsuite_modeled','fact_invoice')}}
--prod_repl.netsuite_modeled.fact_invoice
GROUP BY 1,3,4,5,6
),

-- assumed: invoice create_dt new record only happens when there is inquiry activity, hence part of dedupe - grain
invoice_activity as (
SELECT inquiry_id, checkin_dt, checkout_dt, create_dt, update_dt
FROM (
    SELECT
        inquiry_id, checkin_dt,
        checkout_dt, create_dt, update_dt,
        row_number() over (partition by inquiry_id, checkin_dt,
                checkout_dt, create_dt order by update_dt) as count_activity
    FROM {{source('netsuite_modeled','fact_invoice')}}
    --prod_repl.netsuite_modeled.fact_invoice
     )
WHERE count_activity = 1
),

-- netsuite : inquiry amounts, activity dates, stay dates
netsuite_invoice as (
SELECT
    t.inquiry_id,
    t.ns_total,
    t.currency_code,
    t.invoice_dt,
    t.update_dt,
    a.checkin_dt as ns_checkin_dt,
    a.checkout_dt as ns_checkout_dt
FROM invoice_transactions t
LEFT JOIN invoice_activity a
    ON t.inquiry_id = a.inquiry_id and
        t.invoice_dt = a.create_dt and
        t.update_dt = a.update_dt
),

-- derive date formatted month_start_date from accounting period text : recognition revenue
accounting_period_rev_recognition as (
SELECT distinct
    trim(accounting_period) as accounting_period
    --, split_part(trim(accounting_period), ' ',1) as month_txt
    --, m.month
    --, split_part(trim(accounting_period), ' ',2) as year_txt
    --, to_number(trim(split_part(trim(accounting_period), ' ',2))) as year
    , to_date(trim(split_part(trim(accounting_period), ' ',2))||'-'||
        case when length(m.month) = 1 then '0'||to_char(m.month) else to_char(m.month) end||'-01') as month_start_dt
FROM {{source('netsuite_modeled','fact_revenue_recognition')}} r
--prod_repl.netsuite_modeled.fact_revenue_recognition
LEFT JOIN (
           SELECT month, month_name
           FROM prod_repl.core_data_models.dim_date
           ) m ON lower(trim(m.month_name)) = lower(trim(split_part(trim(r.accounting_period), ' ',1))) --month_txt
),

netsuite_recognition_revenue as (
SELECT
    r.accounting_period,
    a.month_start_dt,
    r.inquiry_id,
    u.id as unit_id,
    r.currency_code,
    round(sum(r.amount),4) as amount,
    round(sum(r.amount_local),4) as amount_local
FROM {{source('netsuite_modeled','fact_revenue_recognition')}} r
--prod_repl.netsuite_modeled.fact_revenue_recognition
LEFT JOIN prod_repl.core_data_models.dim_unit u ON trim(r.internal_ref) = trim(u.internal_ref)
LEFT JOIN accounting_period_rev_recognition a ON lower(trim(r.accounting_period)) = lower(trim(a.accounting_period))
GROUP BY 1,2,3,4,5
),

-- derive date formatted month_start_date from accounting period text : hospitality discount adj
accounting_period_hospitality_disc_adj as (
SELECT distinct
    trim(h.accounting_period) as accounting_period,
    to_date(trim(split_part(trim(h.accounting_period), ' ',2))||'-'||
        case when length(m.month) = 1 then '0'||to_char(m.month) else to_char(m.month) end||'-01') as month_start_dt
FROM {{source('netsuite_modeled','fact_hospitality_discount_adj')}} h
--prod_repl.netsuite_modeled.fact_hospitality_discount_adj
LEFT JOIN (
           SELECT month, month_name
           FROM prod_repl.core_data_models.dim_date
          ) m ON lower(trim(m.month_name)) = lower(trim(split_part(trim(h.accounting_period), ' ',1))) --month_txt
),

netsuite_hospitality_discount_adj as (
SELECT
    r.accounting_period,
    a.month_start_dt,
    r.inquiry_id,
    u.id as unit_id,
    r.currency_code,
    round(sum(r.amount),4) as amount,
    round(sum(r.amount_local),4) as amount_local
FROM {{source('netsuite_modeled','fact_hospitality_discount_adj')}} r
--prod_repl.netsuite_modeled.fact_hospitality_discount_adj
LEFT JOIN prod_repl.core_data_models.dim_unit u ON trim(r.internal_ref) = trim(u.internal_ref)
LEFT JOIN accounting_period_hospitality_disc_adj a ON lower(trim(r.accounting_period)) = lower(trim(a.accounting_period))
GROUP BY 1,2,3,4,5
)

SELECT
    r.date as activity_dt,
    r.parent_inquiry_id,
    r.table_source,
    r.inquiry_id,
    r.unit_id,
    r.currency_code,
    r.charge_local,
    r.cdm_checkin_dt,
    r.cdm_checkout_dt,
    r.state,
    r.booked_days,
    r.length_of_stay,
    r.days_before_arrival,
    r.flag,

    i.ns_total          as nsi_total,
    i.currency_code     as nsi_currency_code,
    i.invoice_dt        as nsi_invoice_dt,
    i.update_dt         as nsi_update_dt,
    i.ns_checkin_dt     as nsi_checkin_dt,
    i.ns_checkout_dt    as nsi_checkout_dt,

    n.accounting_period as nsr_accounting_period,
    n.month_start_dt    as nsr_month_start_dt,
    n.unit_id           as nsr_unit_id,
    n.currency_code     as nsr_currency_code,
    n.amount            as nsr_amount,
    n.amount_local      as nsr_amount_local,

    h.accounting_period as nsh_accounting_period,
    h.month_start_dt    as nsh_month_start_dt,
    h.unit_id           as nsh_unit_id,
    h.currency_code     as nsh_currency_code,
    h.amount            as nsh_amount,
    h.amount_local      as nsh_amount_local
FROM revenue_by_activity r
FULL OUTER JOIN netsuite_invoice i ON r.inquiry_id = i.inquiry_id and r.date = i.invoice_dt
FULL OUTER JOIN netsuite_recognition_revenue n ON r.inquiry_id = n.inquiry_id and date_trunc('month',r.date) = n.month_start_dt
FULL OUTER JOIN netsuite_hospitality_discount_adj h ON r.inquiry_id = h.inquiry_id and date_trunc('month',r.date) = h.month_start_dt
WHERE 1=1
-- and nsi_invoice_dt is null
-- and activity_dt is null
-- and nsr_accounting_period is null
-- and nsh_accounting_period is null