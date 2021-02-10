{{
    config(
        materialized='view',
        schema = "staging"
    )
}}

/*
  Retrieves scheduled payments for inquiries with receivable invoices 
  flagged with payment_plan_present flag.
*/
WITH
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
)

SELECT
    inquiry_id,
    currency_code,
    sum(amount) as amount
FROM scheduled_payments
GROUP BY 1,2