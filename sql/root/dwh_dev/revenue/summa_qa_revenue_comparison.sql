{{
    config(
        materialized='view'
    )
}}

WITH
NS_PROD as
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
    sum(tl.GROSS_AMOUNT*-1) AS NS_Total

  FROM prod_repl.netsuite_public.transactions t
  JOIN prod_repl.netsuite_public.transaction_lines tl on t.transaction_id = tl.transaction_id
  LEFT JOIN prod_repl.netsuite_public.currencies cur on cur.currency_id = T.currency_id
  WHERE transaction_type in ('Credit Memo', 'Invoice') and inquiry_id is not null
  AND tl.item_id is not null
  AND inquiry_id is not null
  GROUP BY 1,2,3
),

NS_STAGING4 as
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
    sum(tl.GROSS_AMOUNT*-1) AS NS_Total

  FROM prod_repl.netsuite_staging4.transactions t
  JOIN prod_repl.netsuite_staging4.transaction_lines tl on t.transaction_id = tl.transaction_id
  LEFT JOIN prod_repl.netsuite_staging4.currencies cur on cur.currency_id = T.currency_id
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
  JOIN prod_repl.flatbook_public.revenue_line_items li ON rri.ID = li.invoice_id AND li.invoice_type = 'Revenue::ReceivableInvoice' AND rri.state = 'paid'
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
  JOIN prod_repl.flatbook_public.revenue_credit_invoices rci ON rci.invoice_id = rri.id AND invoice_type = 'Revenue::ReceivableInvoice' AND rri.state = 'paid'
  JOIN prod_repl.flatbook_public.revenue_line_items li ON rci.id = li.invoice_id AND li.invoice_type = 'Revenue::CreditInvoice'
  JOIN prod_repl.flatbook_public.revenue_line_item_types lit ON li.line_item_type_id = lit.id
  WHERE i.booked_at IS NOT NULL
),

payable_line_items as
(
  SELECT
  i.id as inquiry_id
  ,li.currency as currency_code
  ,lit.booking_item_id as ben_item_id
  ,(li.total_amount * -1.0) as item_total

  FROM prod_repl.flatbook_public.inquiries i
  JOIN prod_repl.flatbook_public.revenue_payable_invoices rpi ON i.id = rpi.subject_id AND rpi.subject_type = 'Inquiry'
  //  Ensure that it is sourced from a paid receivable invoice. Currently flatbook marks the payable invoice as paid even if the receivable wasn't paid for.
  JOIN prod_repl.flatbook_public.revenue_receivable_invoices rri ON rpi.source_id = rri.id AND rpi.source_type = 'Revenue::ReceivableInvoice' AND rri.state = 'paid'
  JOIN prod_repl.flatbook_public.revenue_line_items li ON rpi.id = li.invoice_id AND li.invoice_type = 'Revenue::PayableInvoice'
  JOIN prod_repl.flatbook_public.revenue_line_item_types lit ON li.line_item_type_id = lit.id
  WHERE i.booked_at IS NOT NULL

  AND lit.id = 21 // Only include channel commission until we get rid of tax and transaction fees on payable invoices
),

payable_credit_line_items as
(
  SELECT
  i.id as inquiry_id
  ,li.currency as currency_code
  ,lit.booking_item_id as ben_item_id
  ,li.total_amount as item_total

  FROM prod_repl.flatbook_public.inquiries i
  JOIN prod_repl.flatbook_public.revenue_payable_invoices rpi ON i.id = rpi.subject_id AND rpi.subject_type = 'Inquiry'
  //  Ensure that it is sourced from a paid receivable invoice. Currently flatbook marks the payable invoice as paid even if the receivable wasn't paid for.
  JOIN prod_repl.flatbook_public.revenue_receivable_invoices rri ON rpi.source_id = rri.id AND rpi.source_type = 'Revenue::ReceivableInvoice' AND rri.state = 'paid'
  JOIN prod_repl.flatbook_public.revenue_credit_invoices rci ON rci.invoice_id = rpi.id AND invoice_type = 'Revenue::PayableInvoice'
  JOIN prod_repl.flatbook_public.revenue_line_items li ON rci.id = li.invoice_id AND li.invoice_type = 'Revenue::CreditInvoice'
  JOIN prod_repl.flatbook_public.revenue_line_item_types lit ON li.line_item_type_id = lit.id
  WHERE i.booked_at IS NOT NULL

  AND lit.id = 21 // Only include channel commission until we get rid of tax and transaction fees on payable invoices

),

all_line_items as
(
  select * from receivable_line_items
  union all
  select * from receivable_credit_line_items
  union all
  select * from payable_line_items
  union all
  select * from payable_credit_line_items
),

BEN as
(
  select inquiry_id, currency_code, ben_item_id, sum(item_total) as BEN_Total from all_line_items
  group by 1, 2, 3
),

ADDITIONAL_CHARGES as
(
  select i.id from prod_repl.flatbook_public.inquiries i
  join prod_repl.flatbook_public.revenue_receivable_invoices rri on rri.subject_id = i.id and rri.subject_type = 'Inquiry'
  where rri.state = 'paid'
  and rri.id not in (
    select rri.id from prod_repl.flatbook_public.revenue_receivable_invoices rri
    join prod_repl.flatbook_public.revenue_line_items rli on rli.invoice_id = rri.id and rli.invoice_type = 'Revenue::ReceivableInvoice'
    join prod_repl.flatbook_public.revenue_line_item_types rlit on rlit.id = rli.line_item_type_id
    join prod_repl.flatbook_public.booking_items bi on rlit.booking_item_id = bi.id and bi.charge_type = 1 and bi.name != 'taxes'
  )
)

SELECT DISTINCT
  i.id as inquiry_id,
  i.created_at as booked_at,
  c.name as city,
  rs.name as channel,
  coalesce(BEN.currency_code, NS_PROD.currency_code, NS_STAGING4.currency_code) as currency_code,
  bi.description as item_type,
  COALESCE(BEN_total, 0.0) as ben_total,
  COALESCE(NS_PROD.ns_total, 0.0) as ns_prod_total,
  COALESCE(NS_STAGING4.ns_total, 0.0) as ns_staging4_total,
  CASE when bm.type = 'Booking::Modifications::Extension' then TRUE else FALSE END as extended,
  CASE when bm.type = 'Booking::Modifications::Relocation' then TRUE else FALSE END as relocated,
  CASE when bm.type = 'Booking::Modifications::Cancellation' then TRUE else FALSE END as cancelled,
  CASE when add_ch.id is not null then TRUE else FALSE END as charges,
  CASE when br.id is not null and br.booking_modification_id is null then TRUE else FALSE END as refunds

FROM BEN
FULL OUTER JOIN NS_PROD ON BEN.inquiry_id = NS_PROD.inquiry_id and BEN.ben_item_id = NS_PROD.ben_item_id
FULL OUTER JOIN NS_STAGING4 ON BEN.inquiry_id = NS_STAGING4.inquiry_id and BEN.ben_item_id = NS_STAGING4.ben_item_id
JOIN prod_repl.flatbook_public.booking_items bi on bi.id = COALESCE(BEN.ben_item_id, NS_PROD.ben_item_id, NS_STAGING4.ben_item_id)
JOIN prod_repl.flatbook_public.inquiries i on i.id = COALESCE(BEN.inquiry_id, NS_PROD.inquiry_id, NS_STAGING4.inquiry_id)
JOIN prod_repl.flatbook_public.units u on i.unit_id = u.id
JOIN prod_repl.flatbook_public.cities c on u.city_id = c.id
JOIN prod_repl.flatbook_public.rental_sites rs on i.rental_site_id = rs.id
LEFT JOIN prod_repl.flatbook_public.booking_modifications bm on bm.source_inquiry_id = i.id
LEFT JOIN prod_repl.flatbook_public.booking_refunds br on br.inquiry_id = i.id
LEFT JOIN ADDITIONAL_CHARGES add_ch on i.id = add_ch.id
WHERE i.created_at >= '2019-11-01'
