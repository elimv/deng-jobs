{{
    config(
        materialized='incremental',
        unique_key='line_item_id',
        partition_by=['datestr'] 
    )
}}

with combined as(
SELECT DISTINCT
row_number() over ( order by bs.bill_date) as line_item_id,
li.displayname as item_type,
mli.account_id as guest_account_id,
ml.unit_id as unit_id,
to_date(bs.bill_date) as bill_date,
tl.date_created::timestamp_ntz as created_timestamp,
tl.date_last_modified::timestamp_ntz as updated_timestamp,
to_date(tl.date_last_modified::timestamp_ntz) as datestr,
coalesce(mli.currency, c.currency) as currency_code,
mli.uniq_key as booking_id,
ml.master_lease_id as inquiry_id,
bs.bill_amount_foreign as gross_total_local,
'LTR' as revenue_type

FROM {{source('netsuite', 'billing_schedule')}} bs
LEFT JOIN {{source('netsuite', 'transactions')}} t on t.transaction_id = bs.transaction_id
LEFT JOIN {{source('netsuite', 'transaction_lines')}} tl on t.transaction_id = tl.transaction_id
LEFT JOIN {{source('netsuite', 'master_lease')}} ml on ml.master_lease_id = tl.master_lease_id
LEFT JOIN {{source('netsuite', 'items')}} li on tl.item_id = li.item_id
LEFT JOIN {{source('flatbook', 'lease_inquiries')}} mli on mli.id = ml.master_lease_id
LEFT JOIN {{source('flatbook','cities')}} c ON mli.city = c.name

UNION

SELECT DISTINCT
li.id as line_item_id
,lit.item_type
,i.account_id as guest_account_id
,i.unit_id
,to_date(rri.created_at::timestamp_ntz) as bill_date
,li.created_at::timestamp_ntz as created_timestamp
,li.updated_at::timestamp_ntz as updated_timestamp
,to_date(li.updated_at::timestamp_ntz) as datestr
,li.currency as currency_code
,i.uniq_key as booking_id
,i.id as inquiry_id
,li.total_amount as gross_total_local
,'STR' as revenue_type

FROM {{source('flatbook', 'inquiries')}} i
JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id
JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rri.ID = li.invoice_id
JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID
WHERE li.invoice_type = 'Revenue::ReceivableInvoice')

select

c.* 
from combined c

{% if is_incremental() %}
  where to_date(c.updated_timestamp::timestamp_ntz) >= CURRENT_TIMESTAMP() - INTERVAL '1 DAY' 
{% endif %}