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
    ,i.booked_at
    ,null as modified_at
    ,null as modification 
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,i.referring_inquiry_id
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount
          ELSE 0 END as gross_total_local
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount * COALESCE(fx.us_exchange_rate,1) 
          ELSE 0 END as gross_total_usd
    ,'STR' as revenue_type
    ,rri.state as invoice_state
    ,'no refund' as refund_state
    ,'receivable' as invoice_type 
    ,li.created_at::timestamp_ntz as created_at
    ,li.updated_at::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id and rri.subject_type = 'Inquiry'
    JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rri.ID = li.invoice_id AND li.invoice_type = 'Revenue::ReceivableInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID  
    LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
    LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
    LEFT JOIN {{ref('dim_currency')}} fx on
    fx.currency_code = coalesce(li.currency, c.currency) and to_date(i.booked_at) = to_date(fx.date)
    WHERE to_date(li.created_at::timestamp_ntz) >= '2019-11-01'
    and rri._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE

UNION -- First Result set is receivable invoices, and all amounts are positive values.  Result set below is all credit memos and amounts are all negative values

    SELECT DISTINCT
    li.id as line_item_id
    ,lit.item_type
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,null as modified_at
    ,null as modification 
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,i.referring_inquiry_id
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as gross_total_local
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount * COALESCE(fx.us_exchange_rate,1)*-1 
          ELSE 0 END as gross_total_usd
    ,'STR' as revenue_type
    ,rri.state as invoice_state
    ,br.state as refund_state
    ,'credit' as invoice_type 
    ,li.created_at::timestamp_ntz as created_timestamp
    ,li.updated_at::timestamp_ntz as updated_timestamp
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id and rri.subject_type = 'Inquiry'
    JOIN {{source('flatbook_public', 'revenue_credit_invoices')}} rci ON rci.invoice_id = rri.id and invoice_type = 'Revenue::ReceivableInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rci.ID = li.invoice_id AND li.invoice_type = 'Revenue::CreditInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID 
    LEFT JOIN {{source('flatbook', 'booking_refunds')}} br on rci.subject_id=br.id
    LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
    LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
    LEFT JOIN {{ref('dim_currency')}} fx on
    fx.currency_code = coalesce(li.currency, c.currency) and to_date(i.booked_at) = to_date(fx.date)
    WHERE to_date(li.created_at::timestamp_ntz) >= '2019-11-01'
    and rri._fivetran_deleted = FALSE
    and rci._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and (br.state in ('closed', 'approved') or br.state is null)




{% if is_incremental() %}
  AND updated_timestamp::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }} ) 
{% endif %}