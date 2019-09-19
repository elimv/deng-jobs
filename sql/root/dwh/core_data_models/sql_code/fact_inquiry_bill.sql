{{
    config(
        materialized='incremental',
        unique_key='line_item_id' 
    )
}}

SELECT
lit.item_type
,li.id as line_item_id
,i.account_id as guest_account_id
,i.unit_id
,li.created_at
,li.updated_at
,current_date() as bi_updated_at
,li.currency as currency_code
,i.uniq_key as booking_id
,i.id as inquiry_id
,rri.created_at as bill_date #Need to validate this
,to_date(li.updated_at) as partition
,SUM(li.total_amount) as gross_total_local


FROM "PROD_REPL"."FLATBOOK_PUBLIC"."INQUIRIES" i
JOIN "PROD_REPL"."FLATBOOK_PUBLIC"."REVENUE_RECEIVABLE_INVOICES" rri ON i.ID = rri.subject_id
JOIN "PROD_REPL"."FLATBOOK_PUBLIC"."REVENUE_LINE_ITEMS" li ON rri.ID = li.invoice_id
JOIN "PROD_REPL"."FLATBOOK_PUBLIC"."REVENUE_LINE_ITEM_TYPES" lit ON li.line_item_type_id = lit.ID
WHERE li.invoice_type = 'Revenue::ReceivableInvoice'
GROUP BY
1,2,3,4,5,6,7,8,9,10,11,12

{% if is_incremental() %}
  and li.updated_at > (select max(li.updated_at) from {{ this }}) 
{% endif %}