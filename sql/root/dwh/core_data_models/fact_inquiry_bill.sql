{{
    config(
        materialized='incremental',
        unique_key='line_item_id' 
    )
}}

SELECT
li.id as line_item_id
,lit.item_type
,i.account_id as guest_account_id
,i.unit_id
,li.created_at
,li.updated_at
,current_date() as bi_updated_at
,li.currency as currency_code
,i.uniq_key as booking_id
,i.id as inquiry_id
,to_date(li.updated_at) as partition
,SUM(li.total_amount) as gross_total_local


FROM flatbook_public.inquiries i
JOIN flatbook_public.revenue_receivable_invoices rri ON i.ID = rri.subject_id
JOIN flatbook_public.revenue_line_items li ON rri.ID = li.invoice_id
JOIN flatbook_public.revenue_line_item_types lit ON li.line_item_type_id = lit.ID
WHERE li.invoice_type = 'Revenue::ReceivableInvoice'

{% if is_incremental() %}
  and li.updated_at > (select max(li.updated_at) from {{ this }}) 
{% endif %}