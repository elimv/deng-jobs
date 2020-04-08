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
),

billing_schedule as (
select distinct
  transaction_id
  ,sum(bill_net_amount_foreign) as bill_net_amount_foreign
  ,bill_date
  ,row_number() over (partition by transaction_id order by bill_date asc) as schedule_order
  ,row_number() over (partition by transaction_id order by bill_date desc) as reverse_schedule_order
  ,lag(bill_date,-1) over (partition by transaction_id order by bill_date desc) as last_bill_date
    ,lag(bill_date,1) over (partition by transaction_id order by bill_date desc) as next_bill_date
  from {{source('netsuite','billing_schedule')}}
  where _fivetran_deleted = FALSE
and transaction_line_id <>0
    group by 1,3
),

lease_inquiries as (
select distinct
concat(ml.master_lease_id,'-',bs.bill_date) as primary_key
,ml.master_lease_id
,case when len(master_lease_name)>4 and len(regexp_substr(master_lease_name,'/.*$'))=6 then substr(regexp_substr(master_lease_name,'/.*$'),3,4)
      when len(master_lease_name)=4 then master_lease_name 
      else null end::number as lease_id 
,ml.master_lease_name
,ml.lease_signing_date
,ml.lease_start_date
,ml.lease_end_date
,e.sonder_unit_id::number as unit_id
,sum(bs.bill_net_amount_foreign) as bill_net_amount_foreign
,c.symbol as currency
,bs.schedule_order
,coalesce(bs.last_bill_date, ml.lease_start_date) as last_bill_date
,bs.bill_date
,coalesce(bs.next_bill_date, ml.lease_end_date) as next_bill_date
,case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as days
/*,bs.bill_net_amount_foreign/
case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as daily_rate*/
 ,ml.last_modified_date     
from {{source('netsuite','master_lease')}} ml
join {{source('netsuite','entity')}} e on ml.unit_id = e.entity_id
join (select distinct master_lease_id, transaction_id, currency_id from {{source('netsuite','transactions')}} where transaction_type = 'Sales Order') t on ml.master_lease_id = t.master_lease_id
join billing_schedule bs on t.transaction_id = bs.transaction_id
join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id 
where ml.master_lease_id = 3369
group by 1,2,3,4,5,6,7,8,10,11,12,13,14,15,16)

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
    ,coalesce(m.event_timestamp::timestamp_ntz,i.booked_at::timestamp_ntz) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification 
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rri.id as invoice_id
    ,CASE WHEN rri.state = 'paid' THEN li.total_amount
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' AND coalesce(sp.state,'null') not in ('scheduled', 'failed') THEN li.total_amount
          ELSE 0 END as payment_local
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
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN {{source('flatbook_public', 'revenue_scheduled_payments')}} sp on sp.invoice_id=rri.id
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(m.event_timestamp::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and invoice_state <> 'pending'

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
    ,coalesce(m.event_timestamp::timestamp_ntz,i.booked_at::timestamp_ntz) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rci.id as invoice_id
    ,CASE WHEN rri.state = 'paid' and rci.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' and rci.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as payment_local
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
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(m.event_timestamp::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and rci._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and (br.state in ('closed', 'approved') or br.state is null)
    and rri.state <> 'pending' and rci.state <> 'pending'

UNION ALL-- cancellation vouchers are currently issued through a seperate system and manually redeemed.  They're also at a higher grain, therefore need to be handled through their own CTE.

    SELECT DISTINCT
    cv.id::varchar as line_item_id
    ,'cancellation_voucher' as item_category
    ,'cancellation_voucher' as item_type
    ,'cancellation_voucher' as item_sub_type
    ,'cancellation_voucher' as item_key
    ,i.account_id as guest_account_id
    ,i.unit_id
    ,i.booked_at
    ,cv.cancellation_date::timestamp_ntz as bill_date
    ,cv.cancellation_date::timestamp_ntz as booking_modified_at
    ,cv.reason as booking_modification
    ,cv.currency as currency_code
    ,i.uniq_key as booking_id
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
    ,coalesce(m.event_timestamp::timestamp_ntz,i.booked_at::timestamp_ntz) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification 
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rpi.id as invoice_id
    ,CASE WHEN rri.state = 'paid' and rpi.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' and rpi.state = 'paid' THEN li.total_amount*-1
          ELSE 0 END as payment_local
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
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(m.event_timestamp::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and rri.state <> 'pending' and rpi.state <> 'pending'
    and i.booked_at IS NOT NULL
    AND lit.id = 21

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
    ,coalesce(m.event_timestamp::timestamp_ntz,i.booked_at::timestamp_ntz) as booking_modified_at
    ,coalesce(m.event_type,'none') as booking_modification
    ,coalesce(li.currency, c.currency) as currency_code
    ,i.uniq_key as booking_id
    ,i.id as inquiry_id
    ,rpi.id as invoice_id
    ,CASE WHEN rri.state = 'paid' and rci.state = 'paid' and rpi.state = 'paid' THEN li.total_amount
          ELSE 0 END as charge_local
    ,CASE WHEN rri.state = 'paid' and rci.state = 'paid' and rpi.state = 'paid' THEN li.total_amount
          ELSE 0 END as payment_local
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
    LEFT JOIN modifications m on i.id = m.inquiry_id and m.row_num=1
    LEFT JOIN payments p on rri.id = p.invoice_id
    WHERE (to_date(i.booked_at::timestamp_ntz) >= '2019-11-01' or to_date(m.event_timestamp::timestamp_ntz) >= '2019-11-01')
    and rri._fivetran_deleted = FALSE
    and rci._fivetran_deleted = FALSE
    and li._fivetran_deleted = FALSE
    and lit._fivetran_deleted = FALSE
    and (br.state in ('closed', 'approved') or br.state is null)
    and rri.state <> 'pending' and rpi.state <> 'pending' and rci.state <> 'pending'
    and i.booked_at IS NOT NULL
    AND lit.id = 21

    UNION ALL

    SELECT DISTINCT -- lease_inquiries
    lei.primary_key as line_item_id
    ,'lease payment' as item_category
    ,'lease payment' as item_type
    ,'lease payment' as item_sub_type
    ,'lease payment' as item_key
    ,i.guest_account_id
    ,lei.unit_id
    ,i.booked_at
    ,lei.bill_date::timestamp_ntz
    ,lei.last_modified_date::timestamp_ntz as booking_modified_at
    ,'none' as booking_modification
    ,lei.currency as currency_code
    ,i.booking_id
    ,lei.lease_id as inquiry_id
    ,lei.master_lease_id as invoice_id
    ,bill_net_amount_foreign as charge_local
    ,bill_net_amount_foreign as payment_local
    ,'lease_inquiries' as table_source
    ,case when lei.bill_date < current_date() then 'paid'
          else 'scheduled' end as invoice_state
    ,'none' as refund_state
    ,'lease sales order' as invoice_type 
    ,LEAST(lei.lease_start_date::timestamp_ntz,lei.last_modified_date::timestamp_ntz) as created_at
    ,lei.last_modified_date::timestamp_ntz as updated_at
    from lease_inquiries lei
    left join {{ref('fact_inquiry')}} i on lei.lease_id = i.inquiry_id and i.table_source = 'lease_inquiries'



{% if is_incremental() %}
  WHERE updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}