{{
    config(
        materialized='view',
        schema = "staging"
    )
}}

WITH
NS as
(
  SELECT
    try_to_numeric(coalesce(t.BEN_inquiry_number, t.sonder_id)) as inquiry_id,
    cur.SYMBOL as currency_code,
    CASE
        WHEN trim(tl.memo) = 'Base Fee' THEN 1
        WHEN trim(tl.memo) = 'Cleaning Fee' THEN 2
        WHEN trim(tl.memo) = 'Channel Commission' THEN 3
        WHEN trim(tl.memo) in ('Taxes', 'Tax', 'VAT', 'GST', 'PST') THEN 4
        WHEN trim(tl.memo) = 'Other Fee' THEN 5
        WHEN trim(tl.memo) = 'Transaction Fee' THEN 6
        WHEN trim(tl.memo) = 'Additional Cleaning' THEN 7
        WHEN trim(tl.memo) = 'Parking' THEN 8
        WHEN trim(tl.memo) = 'Towels' THEN 9
        WHEN trim(tl.memo) = 'Shipping' THEN 10
        WHEN trim(tl.memo) = 'Lost Keys' THEN 11
        WHEN trim(tl.memo) = 'Guest Request' THEN 12
        WHEN trim(tl.memo) = 'Furniture or Fixture Damage' THEN 13
        WHEN trim(tl.memo) = 'Unit Damage' THEN 14
        WHEN trim(tl.memo) = 'Building Damage' THEN 15
        WHEN trim(tl.memo) = 'Theft' THEN 16
        WHEN trim(tl.memo) = 'Fixed Discount' THEN 35
        WHEN trim(tl.memo) = 'Percentage Discount' THEN 36
        ELSE 17
    END as ben_item_id,
    sum(tl.AMOUNT_FOREIGN*-1) AS NS_Total

  FROM prod_repl.netsuite_public.transactions t
  JOIN prod_repl.netsuite_public.transaction_lines tl on t.transaction_id = tl.transaction_id
  LEFT JOIN prod_repl.netsuite_public.currencies cur on cur.currency_id = T.currency_id
  WHERE transaction_type in ('Credit Memo', 'Invoice') and inquiry_id is not null
  AND tl.item_id is not null
  AND inquiry_id is not null 
  GROUP BY 1,2,3
),

receivable_line_items as
(
  SELECT
  i.id as inquiry_id
  ,li.currency as currency_code
  ,lit.booking_item_id as ben_item_id
  ,li.total_amount as item_total

  FROM prod_repl.flatbook_public.inquiries i
  JOIN prod_repl.flatbook_public.revenue_receivable_invoices rri ON i.id = rri.subject_id AND rri.subject_type = 'Inquiry'
  JOIN prod_repl.flatbook_public.revenue_line_items li ON rri.ID = li.invoice_id AND li.invoice_type = 'Revenue::ReceivableInvoice' AND (rri.state = 'paid' OR rri.state = 'scheduled')
  JOIN prod_repl.flatbook_public.revenue_line_item_types lit ON li.line_item_type_id = lit.id
  WHERE i.booked_at IS NOT NULL
),

receivable_credit_line_items as
(
  SELECT
  i.id as inquiry_id
  ,li.currency as currency_code
  ,lit.booking_item_id as ben_item_id
  ,(li.total_amount * -1.0) as item_total

  FROM prod_repl.flatbook_public.inquiries i
  JOIN prod_repl.flatbook_public.revenue_receivable_invoices rri ON i.id = rri.subject_id AND rri.subject_type = 'Inquiry'
  JOIN prod_repl.flatbook_public.revenue_credit_invoices rci ON rci.invoice_id = rri.id AND invoice_type = 'Revenue::ReceivableInvoice' AND (rri.state = 'paid' OR rri.state = 'scheduled')
  JOIN prod_repl.flatbook_public.revenue_line_items li ON rci.id = li.invoice_id AND li.invoice_type = 'Revenue::CreditInvoice'
  JOIN prod_repl.flatbook_public.revenue_line_item_types lit ON li.line_item_type_id = lit.id
  WHERE i.booked_at IS NOT NULL
),

all_line_items as
(
  select * from receivable_line_items
  union all
  select * from receivable_credit_line_items
),

BEN as 
(
  select ali.inquiry_id, ali.currency_code, ben_item_id, sum(item_total) as BEN_Total 
  from all_line_items ali
  group by 1, 2, 3
),

ADDITIONAL_CHARGES as
(
  select i.id from prod_repl.flatbook_public.inquiries i
  join prod_repl.flatbook_public.revenue_receivable_invoices rri on rri.subject_id = i.id and rri.subject_type = 'Inquiry'
  where (rri.state = 'paid' OR rri.state = 'scheduled')
  and rri.id not in (
    select rri.id from prod_repl.flatbook_public.revenue_receivable_invoices rri
    join prod_repl.flatbook_public.revenue_line_items rli on rli.invoice_id = rri.id and rli.invoice_type = 'Revenue::ReceivableInvoice'
    join prod_repl.flatbook_public.revenue_line_item_types rlit on rlit.id = rli.line_item_type_id
    join prod_repl.flatbook_public.booking_items bi on rlit.booking_item_id = bi.id and bi.charge_type = 1 and bi.name != 'taxes'
  )
),

MERGE as (
  SELECT DISTINCT
    i.id as inquiry_id,
    i.created_at as booked_at,
    i.updated_at as updated_at,
    c.name as city,
    rs.name as channel,
    coalesce(BEN.currency_code, NS.currency_code) as currency_code,
    bi.description as item_type,
    COALESCE(BEN_Total, 0.0) as ben_total,
    COALESCE(NS_Total, 0.0) as ns_total,
    CASE when bm.type = 'Booking::Modifications::Extension' then TRUE else FALSE END as extended,
    CASE when bm.type = 'Booking::Modifications::Relocation' then TRUE else FALSE END as relocated,
    CASE when bm.type = 'Booking::Modifications::Cancellation' then TRUE else FALSE END as cancelled,
    CASE when add_ch.id is not null then TRUE else FALSE END as charges,
    CASE when br.id is not null and br.booking_modification_id is null then TRUE else FALSE END as refunds
  FROM BEN
  FULL OUTER JOIN NS ON BEN.inquiry_id = NS.inquiry_id and BEN.ben_item_id = NS.ben_item_id
  JOIN prod_repl.flatbook_public.booking_items bi on bi.id = COALESCE(BEN.ben_item_id, NS.ben_item_id)
  JOIN prod_repl.flatbook_public.inquiries i on i.id = COALESCE(BEN.inquiry_id, NS.inquiry_id)
  JOIN prod_repl.flatbook_public.units u on i.unit_id = u.id
  JOIN prod_repl.flatbook_public.cities c on u.city_id = c.id
  JOIN prod_repl.flatbook_public.rental_sites rs on i.rental_site_id = rs.id
  LEFT JOIN prod_repl.flatbook_public.booking_modifications bm on bm.source_inquiry_id = i.id
  LEFT JOIN prod_repl.flatbook_public.booking_refunds br on br.inquiry_id = i.id
  LEFT JOIN ADDITIONAL_CHARGES add_ch on i.id = add_ch.id
  WHERE i.created_at >= '2021-01-01' -- WIP
),

-- TEST: Expect 5 rows
-- select * from MERGE where inquiry_id = 1355387 order by inquiry_id desc;

--- sql/root/dwh/core_data_models/revenue_comparison_scheduled_payments.sql
/*
  Retrieves scheduled payments for inquiries with receivable invoices 
  flagged with payment_plan_present flag.
*/
scheduled_payments as
(
  SELECT
  i.id as inquiry_id
  ,rp.currency as currency_code
  ,rp.amount as amount

  FROM prod_repl.flatbook_public.inquiries i
  JOIN prod_repl.flatbook_public.revenue_receivable_invoices rri ON i.id = rri.subject_id AND rri.subject_type = 'Inquiry' AND rri.payment_plan_present = 1
  JOIN prod_repl.flatbook_public.revenue_line_items li ON rri.ID = li.invoice_id AND li.invoice_type = 'Revenue::ReceivableInvoice' AND (rri.state = 'paid' OR rri.state = 'scheduled')
  JOIN prod_repl.flatbook_public.revenue_line_item_types lit ON li.line_item_type_id = lit.id
  JOIN prod_repl.flatbook_public.revenue_payment_invoices rpi ON rri.ID = rpi.invoice_id AND rpi.invoice_type = 'Revenue::ReceivableInvoice'
  JOIN prod_repl.flatbook_public.revenue_payments rp ON rpi.payment_id = rp.ID AND rp.payment_type_id = 14 -- Scheduled (Not paid yet)
  WHERE i.booked_at IS NOT NULL
  GROUP BY 1,2,3
),

--select * from scheduled_payments;

total_scheduled_payments as
(
  SELECT inquiry_id, currency_code, sum(amount) as total
  FROM scheduled_payments
  GROUP BY 1,2
),

--select * from total_scheduled_payments order by inquiry_id desc;

--- metabase

-- 1) Check potential cause looking at "Engineerig Tracker" sheet: https://bit.ly/3pJS1b3
-- 2) If not there, use our BEN<>NS Debugging document to find root cause: https://sonder.help/en/Engineering/money/ben-netsuite-debugging
-- 3) Enter root cause in query right below associating an inquiry to a cause and save query.

-- References:
---- Revenue Controls: Cross Functional Roadmap: https://app.asana.com/0/1199518235943255/list

-- List of possible scenarios/causes => https://docs.google.com/spreadsheets/d/1GpNa5GiYvGywH47gPXVwwsfJHrzlQAksXMDYMU2Wx18/edit#gid=0

inquiry_to_scenarios AS (
    SELECT * FROM (VALUES 
    -- Causes
    -- https://app.asana.com/0/1199201231671941/1199897470927183/f
    ('1350540', 'LTS: ok now'), 
    ('1349465', 'LTS: ok now'),
    ('1351566', 'LTS: ok now'),
    ('1349593', 'LTS: ok now'),
    ('1349533', 'LTS: ok now'),
    ('1352920', 'LTS: ok now'),
    ('1354156', 'LTS: including scheduled payment still has a diff'),
    ('1351041', 'LTS: including scheduled payment still has a diff'),
    ('1353060', 'LTS: including scheduled payment still has a diff'),
    ('1357169', 'LTS: including scheduled payment still has a diff')
    ) t (inquiryid, cause)
)

select 
    concat('https://admin.sonder.com/inquiries/',rc.inquiry_id::integer) as BEN_URL, --1
    inquiry_to_scenarios.cause, --2
    booked_at, --3
    city, --4
    channel, --5
    coalesce(tsp.total, 0.0) as ben_scheduled_total,--6
    sum(rc.ben_total) as ben_total,
    sum(rc.ns_total) as ns_total, --7,8
    rc.currency_code, --9
    coalesce(fx.rate, 1.0) * abs(sum(rc.ns_total) - (sum(rc.ben_total) - ben_scheduled_total)) as abs_diff_usd, --10
    CASE
        WHEN trim(relocated) = 'true' THEN '✅'
        ELSE '-' 
    END as relocated, --11
    CASE
        WHEN trim(extended) = 'true' THEN '✅'
        ELSE '-' 
    END as extended, --12
    CASE
        WHEN trim(cancelled) = 'true' THEN '✅'
        ELSE '-' 
    END as cancelled, --13
    CASE
        WHEN trim(charges) = 'true' THEN '✅'
        ELSE '-' 
    END as charges, --14
    CASE
        WHEN trim(refunds) = 'true' THEN '✅'
        ELSE '-' 
    END as refunds --15
    
from MERGE rc
left join prod_repl.flatbook_public.currency_exchange_rates fx on rc.booked_at::date = fx.date and rc.currency_code = fx.target and fx.base = 'USD'
left join inquiry_to_scenarios on rc.inquiry_id = inquiry_to_scenarios.inquiryid
left join total_scheduled_payments tsp on tsp.inquiry_id = inquiry_to_scenarios.inquiryid
where rc.booked_at >= current_timestamp - interval '1 week'
and rc.booked_at < current_timestamp - interval '24 hours' -- Buffer for data to sync to Snowflake
group by 1, 2, 3, 4, 5, 6, 9, fx.rate, 11, 12, 13, 14, 15
having abs_diff_usd > 0.02
order by 10 desc
