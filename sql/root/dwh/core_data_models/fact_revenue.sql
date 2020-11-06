{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH payments as (
SELECT
     RI.ID as invoice_id
    ,PT.payment_type
    ,RI.subject_id as inquiry_id
    ,P.vcc
FROM {{source('flatbook_public','revenue_receivable_invoices')}} RI
LEFT JOIN {{source('flatbook_public', 'revenue_payment_invoices')}} PI ON RI.ID = PI.invoice_id
LEFT JOIN {{source('flatbook_public', 'revenue_payments')}} P ON PI.payment_id = P.ID
LEFT JOIN {{source('flatbook_public', 'revenue_payment_types')}} PT ON p.payment_type_id = PT.ID
WHERE RI._fivetran_deleted = FALSE
    and PI._fivetran_deleted = FALSE
    and P._fivetran_deleted = FALSE
    and PT._fivetran_deleted = FALSE
),

dead_inquiry as (
SELECT 
    auditable_id as inquiry_id, 
    max(audits.created_at) as cancelled_date
FROM {{ source('flatbook', 'audits') }}
JOIN  {{source('flatbook', 'inquiries')}} i ON i.id = audits.auditable_id
WHERE auditable_type = 'Inquiry'
    and i.state = 'dead'
    and audits.audited_changes like '%%state%%'
    and audits.audited_changes like '%%dead%%'
GROUP BY 1
),

currency as (
select  
date
,currency_code
,us_exchange_rate
from {{ref('dim_currency')}}

UNION

select
dcp.date
,dcp.currency_code
,dcp.rolling_average_rate as us_exchange_rate
from {{ref('dim_currency_planning')}} dcp
left join {{ref('dim_currency')}} dc on dcp.date=dc.date and dcp.currency_code=dc.currency_code
where dc.date is null 
)

     SELECT DISTINCT -- group bookings are uniquely processed
     it.item_id::varchar as line_item_id
    ,it.displayname as item_category
    ,it.displayname as item_type
    ,it.displayname as item_sub_type
    ,it.displayname as item_key
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,t.trandate::timestamp_ntz as bill_date
    ,c.currency as currency_code
    ,i.uniq_key as booking_id
    ,FALSE as payment_plan_present
    ,i.id as inquiry_id
    ,concat(t.transaction_id, tl.transaction_line_id) as invoice_id
    ,tl.amount_foreign*-1 as charge_local
    ,tl.amount_foreign*-1  as payment_local
    ,'inquiries' as table_source
    ,'paid' as invoice_state
    ,'none' as refund_state
    ,'group booking' as invoice_type 
    ,t.create_date::timestamp_ntz as created_at
    ,t.last_modified_date::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('netsuite', 'transaction_lines')}} tl ON substr(regexp_substr(tl.memo,'/.*$'),3,6) = i.id
    JOIN {{source('netsuite', 'transactions')}} t ON t.transaction_id = tl.transaction_id
    JOIN {{source('netsuite', 'items')}} it ON it.item_id = tl.item_id 
    LEFT JOIN {{source('flatbook', 'units')}} u ON i.unit_id = u.ID
    LEFT JOIN {{source('flatbook', 'cities')}} c ON u.city_id = c.ID
    LEFT JOIN dead_inquiry di ON i.id = di.inquiry_id
    WHERE t._fivetran_deleted = FALSE
    and tl._fivetran_deleted = FALSE
    and it._fivetran_deleted = FALSE
    and t.transaction_id in (20208333) --filtering to group bookings only

UNION

     SELECT DISTINCT
     li.id::varchar as line_item_id
    ,lit.item_category
    ,lit.item_type
    ,lit.item_sub_type
    ,lit.key as item_key
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,rri.created_at::timestamp_ntz as bill_date
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,rri.payment_plan_present
    ,i.id as inquiry_id
    ,rri.id as invoice_id
    ,case when rri.state = 'paid' or (rri.state = 'scheduled' and (p.vcc = TRUE or rri.payment_plan_present = TRUE)) then li.total_amount
          else 0 end as charge_local
    ,case when rri.state = 'paid' and coalesce(sp.state,'null') not in ('scheduled', 'failed') then li.total_amount
          else 0 end as payment_local
    ,'inquiries' as table_source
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
    LEFT JOIN {{source('flatbook_public', 'revenue_scheduled_payments')}} sp ON sp.invoice_id=rri.id
    LEFT JOIN payments p ON rri.id = p.invoice_id
    LEFT JOIN dead_inquiry di ON i.id = di.inquiry_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(di.cancelled_date::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and invoice_state <> 'pending'
    and c.name not ilike 'north pole'

UNION ALL-- First Result set is receivable invoices, and all amounts are positive values.  Result set below is all credit memos and amounts are all negative values

    SELECT DISTINCT
     li.id::varchar as line_item_id
    ,lit.item_category
    ,lit.item_type
    ,lit.item_sub_type
    ,lit.key as item_key
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,rci.created_at::timestamp_ntz as bill_date
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,rri.payment_plan_present
    ,i.id as inquiry_id
    ,rci.id as invoice_id
    ,case when rri.state = 'paid' and rci.state = 'paid' or (rri.state = 'scheduled' and (p.vcc = TRUE or rri.payment_plan_present = TRUE)) then li.total_amount*-1
          else 0 end as charge_local
    ,case when rri.state = 'paid' and rci.state = 'paid' then li.total_amount*-1
          else 0 end as payment_local
    ,'inquiries' as table_source
    ,rci.state as invoice_state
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
    LEFT JOIN payments p on rri.id = p.invoice_id
    LEFT JOIN dead_inquiry di ON i.id = di.inquiry_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(di.cancelled_date::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and rci._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and (br.state in ('closed', 'approved') or br.state is null)
    and rri.state <> 'pending' and rci.state <> 'pending'
    and c.name not ilike 'north pole'

UNION ALL-- cancellation vouchers are currently issued through a seperate system and manually redeemed.  They're also at a higher grain, therefore need to be handled through their own CTE.

    SELECT DISTINCT
    cv.id::varchar as line_item_id
    ,'cancellation voucher' as item_category
    ,'cancellation voucher' as item_type
    ,'cancellation voucher' as item_sub_type
    ,'cancellation voucher' as item_key
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,cv.cancellation_date::timestamp_ntz as bill_date
    ,cv.currency as currency_code
    ,i.uniq_key as booking_id
    ,FALSE as payment_plan_present
    ,i.id as inquiry_id
    ,cv.id as invoice_id
    ,cv.amount*-1 as charge_local
    ,0 as payment_local
    ,'inquiries' as table_source
    ,'complete' as invoice_state
    ,'complete' as refund_state
    ,'credit_voucher' as invoice_type 
    ,cv.created_at::timestamp_ntz as created_at
    ,cv.updated_at::timestamp_ntz as updated_at
    
    FROM {{source('flatbook', 'inquiries')}} i
    JOIN {{source('flatbook_public', 'cancellation_vouchers')}} cv on cv.inquiry_id=i.id

UNION ALL --Need to use payable invoices to get channel commission for booking and homeaway

    SELECT DISTINCT --payable line items (values need to be negative)
     li.id::varchar as line_item_id
    ,lit.item_category
    ,lit.item_type
    ,lit.item_sub_type
    ,lit.key as item_key
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,rpi.created_at::timestamp_ntz as bill_date
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,rri.payment_plan_present
    ,i.id as inquiry_id
    ,rpi.id as invoice_id
    ,case when rri.state = 'paid' and rpi.state = 'paid' or (rri.state = 'scheduled' and (p.vcc = TRUE or rri.payment_plan_present = TRUE)) then li.total_amount*-1
          else 0 end as charge_local
    ,case when rri.state = 'paid' and rpi.state = 'paid' then li.total_amount*-1
          else 0 end as payment_local
    ,'inquiries' as table_source
    ,rpi.state as invoice_state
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
    LEFT JOIN payments p on rri.id = p.invoice_id
    LEFT JOIN dead_inquiry di ON i.id = di.inquiry_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(di.cancelled_date::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and rri.state <> 'pending' and rpi.state <> 'pending'
    and i.booked_at IS NOT NULL
    AND lit.id = 21
    and c.name not ilike 'north pole'

UNION ALL

    SELECT DISTINCT -- payable credits
    li.id::varchar as line_item_id
    ,lit.item_category
    ,lit.item_type
    ,lit.item_sub_type
    ,lit.key as item_key
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,rpi.created_at::timestamp_ntz as bill_date
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,rri.payment_plan_present
    ,i.id as inquiry_id
    ,rpi.id as invoice_id
    ,case when rri.state = 'paid' and rci.state = 'paid' and rpi.state = 'paid' or (rri.state = 'scheduled' and (p.vcc = TRUE or rri.payment_plan_present = TRUE)) then li.total_amount
          else 0 end as charge_local
    ,case when rri.state = 'paid' and rci.state = 'paid' and rpi.state = 'paid' then li.total_amount
          else 0 end as payment_local
    ,'inquiries' as table_source
    ,rpi.state as invoice_state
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
    LEFT JOIN payments p on rri.id = p.invoice_id
    LEFT JOIN dead_inquiry di ON i.id = di.inquiry_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(di.cancelled_date::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and rci._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and (br.state in ('closed', 'approved') or br.state is null)
    and rri.state <> 'pending' and rpi.state <> 'pending' and rci.state <> 'pending'
    and i.booked_at IS NOT NULL
    AND lit.id = 21
    and c.name not ilike 'north pole'

    UNION ALL

    SELECT DISTINCT -- lease_inquiries
    lei.line_item_id
    ,'lease payment' as item_category
    ,lei.item_type as item_type
    ,lei.item_type as item_sub_type
    ,lei.item_type as item_key
    ,lei.guest_account_id
    ,coalesce(i.unit_id,lei.unit_id) as unit_id
    ,lei.booked_at
    ,lei.bill_date::timestamp_ntz
    ,lei.currency_code
    ,lei.booking_id
    ,FALSE as payment_plan_present
    ,lei.inquiry_id
    ,lei.invoice_id
    ,lei.net_amount_foreign as charge_local
    ,lei.net_amount_foreign as payment_local
    ,'lease_inquiries' as table_source
    ,lei.invoice_state
    ,lei.refund_state
    ,lei.invoice_type
    ,lei.created_at
    ,lei.updated_at
    from {{source('netsuite_modeled','fact_lease_inquiries')}} lei
    left join {{source('flatbook','lease_inquiries')}} i on lei.inquiry_id=i.id



{% if is_incremental() %}
  WHERE updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}