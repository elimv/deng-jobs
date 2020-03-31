{{
    config(
        materialized='incremental',
        unique_key='line_item_id'
    )
}}

with modifications as (
SELECT 
inquiry_id
,event_type
,event_timestamp
,row_number() over (partition by inquiry_id order by event_timestamp asc) as row_num
FROM {{ref('fact_inquiry_status_change')}}),

payments as (
SELECT
RI.ID as invoice_id
,PT.payment_type
,RI.subject_id as inquiry_id
FROM {{source('flatbook_public','revenue_receivable_invoices')}} RI
LEFT JOIN {{source('flatbook_public', 'revenue_payment_invoices')}} PI on RI.ID = PI.invoice_id
LEFT JOIN {{source('flatbook_public', 'revenue_payments')}} P on PI.payment_id = P.ID
LEFT JOIN {{source('flatbook_public', 'revenue_payment_types')}} PT on p.payment_type_id = PT.ID
WHERE RI._fivetran_deleted = FALSE
    and PI._fivetran_deleted = FALSE
    and P._fivetran_deleted = FALSE
    and PT._fivetran_deleted = FALSE
),

currency as (
select * from {{ref('dim_currency')}}

UNION

select dcp.* from {{ref('dim_currency_planning')}} dcp
left join {{ref('dim_currency')}} dc on dcp.date=dc.date and dcp.currency_code=dc.currency_code
where dc.date is null 
)

    SELECT DISTINCT
    li.id as line_item_id
    ,lit.item_type
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,coalesce(m.event_timestamp,i.booked_at) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification 
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rri.id as invoice_id
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' AND coalesce(sp.state,'null') not in ('scheduled', 'failed') THEN li.total_amount
          ELSE 0 END as payment_local
    ,'STR' as revenue_type
    ,rri.state as invoice_state
    ,'none' as refund_state
    ,'receivable' as invoice_type 
    ,li.created_at::timestamp_ntz as created_at
    ,li.updated_at::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id and rri.subject_type = 'Inquiry'
    JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rri.ID = li.invoice_id AND li.invoice_type = 'Revenue::ReceivableInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID  
    LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
    LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN {{source('flatbook_public', 'revenue_scheduled_payments')}} sp on sp.invoice_id=rri.id
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE to_date(li.created_at::timestamp_ntz) >= '2019-11-01'
    and rri._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and invoice_state <> 'pending'

UNION -- First Result set is receivable invoices, and all amounts are positive values.  Result set below is all credit memos and amounts are all negative values

    SELECT DISTINCT
    li.id as line_item_id
    ,lit.item_type
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,coalesce(m.event_timestamp,i.booked_at) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rri.id as invoice_id
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as payment_local
    ,'STR' as revenue_type
    ,rri.state as invoice_state
    ,coalesce(br.state,'none') as refund_state
    ,'credit' as invoice_type 
    ,li.created_at::timestamp_ntz as created_at
    ,li.updated_at::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON i.ID = rri.subject_id and rri.subject_type = 'Inquiry'
    JOIN {{source('flatbook_public', 'revenue_credit_invoices')}} rci ON rci.invoice_id = rri.id and invoice_type = 'Revenue::ReceivableInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rci.ID = li.invoice_id AND li.invoice_type = 'Revenue::CreditInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID 
    LEFT JOIN {{source('flatbook', 'booking_refunds')}} br on rci.subject_id=br.id
    LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
    LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE to_date(li.created_at::timestamp_ntz) >= '2019-11-01'
    and rri._fivetran_deleted = FALSE
    and rci._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and (br.state in ('closed', 'approved') or br.state is null)
    and invoice_state <> 'pending'

UNION -- cancellation vouchers are currently issued through a seperate system and manually redeemed.  They're also at a higher grain, therefore need to be handled through their own CTE.

    SELECT DISTINCT
    cv.id as line_item_id
    ,'cancellation_voucher' as item_type
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,cv.cancellation_date as booking_modified_at
    ,cv.reason as booking_modification
    ,cv.currency as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,cv.id as invoice_id
    ,cv.amount*-1 as charge_local
    ,0 as payment_local
    ,'STR' as revenue_type
    ,'complete' as invoice_state
    ,'complete' as refund_state
    ,'credit_voucher' as invoice_type 
    ,cv.created_at::timestamp_ntz as created_at
    ,cv.updated_at::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'cancellation_vouchers')}} cv on cv.inquiry_id=i.id

UNION ALL --Need to use payable invoices to get channel commission for booking and homeaway

    SELECT DISTINCT --payable line items (values need to be negative)
    li.id as line_item_id
    ,lit.item_type
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,coalesce(m.event_timestamp,i.booked_at) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification 
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rpi.id as invoice_id
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as payment_local
    ,'STR' as revenue_type
    ,rri.state as invoice_state
    ,'none' as refund_state
    ,'payable' as invoice_type 
    ,li.created_at::timestamp_ntz as created_at
    ,li.updated_at::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'revenue_payable_invoices')}} rpi ON i.id = rpi.subject_id AND rpi.subject_type = 'Inquiry'
    --Ensure that it is sourced from a paid receivable invoice. Currently flatbook marks the payable invoice as paid even if the receivable wasn't paid for.
    JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON rpi.source_id = rri.id AND rpi.source_type = 'Revenue::ReceivableInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rpi.id = li.invoice_id AND li.invoice_type = 'Revenue::PayableInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID  
    LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
    LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE to_date(li.created_at::timestamp_ntz) >= '2019-11-01'
    and rri._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and invoice_state <> 'pending'
    and i.booked_at IS NOT NULL
    AND lit.id = 21

UNION 

    SELECT DISTINCT -- payable credits
    li.id as line_item_id
    ,lit.item_type
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,coalesce(m.event_timestamp,i.booked_at) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rri.id as invoice_id
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount
          ELSE 0 END as payment_local
    ,'STR' as revenue_type
    ,rri.state as invoice_state
    ,coalesce(br.state,'none') as refund_state
    ,'payable_credit' as invoice_type 
    ,li.created_at::timestamp_ntz as created_at
    ,li.updated_at::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'revenue_payable_invoices')}} rpi ON i.id = rpi.subject_id AND rpi.subject_type = 'Inquiry'
    --Ensure that it is sourced from a paid receivable invoice. Currently flatbook marks the payable invoice as paid even if the receivable wasn't paid for.
    JOIN {{source('flatbook_public', 'revenue_receivable_invoices')}} rri ON rpi.source_id = rri.id AND rpi.source_type = 'Revenue::ReceivableInvoice'
    JOIN {{source('flatbook_public', 'revenue_credit_invoices')}} rci ON rci.invoice_id = rpi.id AND invoice_type = 'Revenue::PayableInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_items')}} li ON rci.ID = li.invoice_id AND li.invoice_type = 'Revenue::CreditInvoice'
    JOIN {{source('flatbook_public', 'revenue_line_item_types')}} lit ON li.line_item_type_id = lit.ID 
    LEFT JOIN {{source('flatbook', 'booking_refunds')}} br on rci.subject_id=br.id
    LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
    LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE to_date(li.created_at::timestamp_ntz) >= '2019-11-01'
    and rri._fivetran_deleted = FALSE
    and rci._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and (br.state in ('closed', 'approved') or br.state is null)
    and invoice_state <> 'pending'
    and i.booked_at IS NOT NULL
    AND lit.id = 21


{% if is_incremental() %}
  AND li.updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}