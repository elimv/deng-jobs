{{
    config(
        materialized='incremental',
        unique_key='line_item_id'
    )
}}

SELECT DISTINCT
li.id as line_item_id
,lit.item_type
,i.account_id as guest_account_id
,i.unit_id
,to_date(rri.created_at::timestamp_ntz) as bill_date
,to_date(li.updated_at::timestamp_ntz) as datestr
,coalesce(li.currency, c.currency) as currency_code
,i.uniq_key as booking_id
,i.id as inquiry_id
,li.total_amount as gross_total_local
,'STR' as revenue_type
,li.created_at::timestamp_ntz as created_timestamp
,li.updated_at::timestamp_ntz as updated_timestamp

FROM {{source('flatbook', 'inquiries')}} i
JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id
JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rri.ID = li.invoice_id
JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID
LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
  JOIN (
    SELECT 
    i.id, 
    max(li.created_at::timestamp_ntz) as created_at 
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id
    JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rri.ID = li.invoice_id
      group by i.id) as a  
  on
   li.created_at::timestamp_ntz >= timestampadd('hour',-1,a.created_at::timestamp_ntz)
  and i.id = a.id
WHERE li.invoice_type = 'Revenue::ReceivableInvoice'
AND to_date(li.created_at::timestamp_ntz) > '2019-09-29'

{% if is_incremental() %}
  AND li.updated_at::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }} ) 
{% endif %}