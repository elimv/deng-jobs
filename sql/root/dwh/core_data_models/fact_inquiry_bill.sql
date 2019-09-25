{{
    config(
        materialized='incremental',
        unique_key='line_item_id' 
    )
}}

with combined as(
SELECT DISTINCT
tl.transaction_line_id as line_item_id,
i.displayname as item_type,
0 as guest_account_id,
--ml.unit_id as unit_id,
0 as unit_id,
to_date(bs.bill_date) as bill_date,
tl.date_created::timestamp_ntz as created_at,
tl.date_last_modified::timestamp_ntz as updated_at,
current_date() as bi_updated_at,
coalesce(cur.SYMBOL, 'no currency') as currency_code,
'manual' as booking_id,
bs.ben_inquiry_number as inquiry_id,
to_date(tl.date_created) as partition,
bs.bill_amount_foreign as gross_total_local,
'LTR' as revenue_type

FROM {{source('netsuite', 'billing_schedule')}} bs
JOIN {{source('netsuite', 'transactions')}} t on t.transaction_id = bs.transaction_id
JOIN {{source('netsuite', 'transaction_lines')}} tl on t.transaction_id = tl.transaction_id
--JOIN {{source('netsuite', 'master_lease')}} ml on ml.master_lease_id = tl.master_lease_id
JOIN {{source('netsuite', 'items')}} i on tl.item_id = i.item_id
JOIN {{source('netsuite', 'currencies')}} cur on cur.currency_id = T.currency_id

UNION

SELECT DISTINCT
li.id as line_item_id
,lit.item_type
,i.account_id as guest_account_id
,i.unit_id
,to_date(rri.created_at::timestamp_ntz) as bill_date
,li.created_at::timestamp_ntz
,li.updated_at::timestamp_ntz as updated_at
,current_date() as bi_updated_at
,li.currency as currency_code
,i.uniq_key as booking_id
,i.id as inquiry_id
,to_date(li.updated_at::timestamp_ntz) as partition
,li.total_amount as gross_total_local
,'STR' as revenue_type

FROM {{source('flatbook', 'inquiries')}} i
JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id
JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rri.ID = li.invoice_id
JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID
WHERE li.invoice_type = 'Revenue::ReceivableInvoice')

select * from combined c

{% if is_incremental() %}
  where c.updated_at::timestamp_ntz > (select dateadd(day, -1, max(updated_at::timestamp_ntz)) from {{ this }}) 
{% endif %}