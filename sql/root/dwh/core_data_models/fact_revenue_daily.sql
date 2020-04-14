{{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

with price_weight as (select 
bp.price_dt
,bp.price
,case sum(bp.price) OVER (PARTITION BY bp.inquiry_id)
        when 0 then 0
        else  price/sum(bp.price) OVER (PARTITION BY bp.inquiry_id) 
       end AS price_weight
,sum(bp.price) OVER (PARTITION BY bp.inquiry_id) as total       
,i.id as inquiry_id
,count(bp.price_dt) over (partition by bp.inquiry_id) as staynights_pricing
,datediff('day',i.check_in_dt,i.check_out_dt) as staynights
,i.check_in_dt
,i.check_out_dt
,i.state
,case when count(bp.price_dt) over (partition by bp.inquiry_id) <>  datediff('day',i.check_in_dt,i.check_out_dt) then 0 else 1 end as staynight_match
from {{source('flatbook','booking_pricings')}} bp
right join (select distinct 
             i.id
             ,i.check_in_dt
             ,i.check_out_dt
             ,coalesce(sc.event_type,i.state) as state
	from {{source('flatbook','inquiries')}} i 
    left join (select
    	       inquiry_id
    	       ,event_type
    	       ,row_number() over (partition by inquiry_id order by event_timestamp desc) as latest
    	       from {{ref('fact_inquiry_status_change')}}) sc on sc.inquiry_id = i.id WHERE coalesce(latest,1) = 1)
     i on i.id=bp.inquiry_id),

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
concat(ml.master_lease_id,'-',bs.transaction_id,'-',bs.bill_date) as line_item_id
,ml.master_lease_id as invoice_id
,case when len(master_lease_name)>4 and len(regexp_substr(master_lease_name,'/.*$'))=6 then substr(regexp_substr(master_lease_name,'/.*$'),3,4)
      when len(master_lease_name)=4 then master_lease_name 
      else null end::number as inquiry_id 
,ml.master_lease_name
,ml.lease_signing_date
,ml.lease_start_date
,ml.lease_end_date
,e.sonder_unit_id::number as unit_id
,sum(bs.bill_net_amount_foreign) as charge_local
,sum(bs.bill_net_amount_foreign) as payment_local
  ,sum(bs.bill_net_amount_foreign)/
case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as daily_rate
,c.symbol as currency_code
,bs.schedule_order
,bs.reverse_schedule_order  
,coalesce(bs.last_bill_date, ml.lease_start_date) as last_bill_date
,bs.bill_date
,coalesce(bs.next_bill_date, ml.lease_end_date) as next_bill_date
,case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as days
,'lease payment' as item_type
,i.guest_account_id
,i.booked_at
,i.state
,i.table_source
,case when bs.bill_date < current_date() then 'paid'
          else 'scheduled' end as invoice_state
,'none' as refund_state
    ,'lease sales order' as invoice_type 
,LEAST(ml.lease_start_date::timestamp_ntz,ml.last_modified_date::timestamp_ntz) as created_at
 ,ml.last_modified_date::timestamp_ntz as updated_at     
from {{source('netsuite','master_lease' )}} ml
join {{source('netsuite','entity')}} e on ml.unit_id = e.entity_id
join (select distinct master_lease_id, transaction_id, currency_id from {{source('netsuite','transactions')}} where transaction_type = 'Sales Order') t on ml.master_lease_id = t.master_lease_id
join billing_schedule bs on t.transaction_id = bs.transaction_id
join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id 
left join {{ref('fact_inquiry')}} i on case when len(master_lease_name)>4 and len(regexp_substr(master_lease_name,'/.*$'))=6 then substr(regexp_substr(master_lease_name,'/.*$'),3,4)
      when len(master_lease_name)=4 then master_lease_name 
      else null end::number = i.inquiry_id and i.table_source = 'lease_inquiries'
where i.state_derived = 'booked'
group by 1,2,3,4,5,6,7,8,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28),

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
),

financials as(
/*need to calculate price differently if there are missing dates or prices in booking_pricings for an inquiry*/
select 
concat(fb.line_item_id, fb.inquiry_id, to_date(pw.price_dt)) as primary_key
,fb.line_item_id
,fb.item_type
,fb.guest_account_id
,fb.unit_id
,fb.booked_at
,fb.currency_code
,fb.inquiry_id
,fb.invoice_id
,fb.invoice_state
,fb.invoice_type
,fb.table_source
,fb.refund_state 
,pw.state as inquiry_state
,fb.charge_local * pw.price_weight as daily_charge_local
,fb.payment_local * pw.price_weight as daily_payment_local
,pw.price_dt as date
,fb.created_at
,fb.updated_at
from {{ref('fact_revenue')}} fb 
join price_weight pw on fb.inquiry_id = pw.inquiry_id and fb.table_source = 'inquiries'
where pw.staynight_match=1
and abs(pw.total)>0.05


UNION

select distinct
concat(fb.line_item_id, fb.inquiry_id, d.date) as primary_key
,fb.line_item_id
,fb.item_type
,fb.guest_account_id
,fb.unit_id
,fb.booked_at
,fb.currency_code
,fb.inquiry_id
,fb.invoice_id
,fb.invoice_state
,fb.invoice_type
,fb.table_source
,fb.refund_state 
,pw.state as inquiry_state
,fb.charge_local/ datediff('day',pw.check_in_dt, pw.check_out_dt) as daily_charge_local
,fb.payment_local/ datediff('day',pw.check_in_dt, pw.check_out_dt) as daily_payment_local
,d.date
,fb.created_at
,fb.updated_at
from {{ref('dim_date')}} d
join price_weight pw on to_date(d.date) >= to_date(pw.check_in_dt) and to_date(d.date) < to_date(pw.check_out_dt)
join {{ref('fact_revenue')}} fb on fb.inquiry_id = pw.inquiry_id and fb.table_source = 'inquiries'
where (pw.staynight_match=0
or abs(pw.total)<0.05)


UNION

select distinct
concat(fb.line_item_id, fb.inquiry_id, d.date) as primary_key
,fb.line_item_id
,fb.item_type
,fb.guest_account_id
,fb.unit_id
,fb.booked_at
,fb.currency_code
,fb.inquiry_id
,fb.invoice_id
,fb.invoice_state
,fb.invoice_type
,fb.table_source
,fb.refund_state 
,pw.state as inquiry_state
,fb.charge_local
,fb.payment_local
,d.date
,fb.created_at
,fb.updated_at
from {{ref('dim_date')}} d
join price_weight pw on to_date(d.date) = to_date(pw.check_in_dt)
join {{ref('fact_revenue')}} fb on fb.inquiry_id = pw.inquiry_id and fb.table_source = 'inquiries'
where ((pw.staynight_match=0
and pw.staynights = 0)
or (pw.staynights = 0 and pw.staynights_pricing=0))

UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id
,l.item_type
,l.guest_account_id
,l.unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
from lease_inquiries l
join {{ref('dim_date')}} d on d.date >= l.lease_start_date and d.date < l.bill_date
  where schedule_order = 1 and reverse_schedule_order <> 1 and l.lease_start_date<>l.bill_date

UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id
,l.item_type
,l.guest_account_id
,l.unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
FROM lease_inquiries l
join {{ref('dim_date')}} d on d.date >= l.bill_date and d.date < l.next_bill_date
  where (schedule_order = 1 and l.lease_start_date=l.bill_date and reverse_schedule_order <> 1)
  or (schedule_order <> 1 and reverse_schedule_order <> 1)
 
UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id
,l.item_type
,l.guest_account_id
,l.unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
FROM lease_inquiries l
join {{ref('dim_date')}} d on d.date > l.bill_date and d.date <= l.lease_end_date
  where reverse_schedule_order=1 and schedule_order <> 1 and l.bill_date<>l.lease_end_date
  
UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id
,l.item_type
,l.guest_account_id
,l.unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
FROM lease_inquiries l
join {{ref('dim_date')}} d on d.date between l.lease_start_date and l.lease_end_date
  where reverse_schedule_order=1 and schedule_order = 1 
  
UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id
,l.item_type
,l.guest_account_id
,l.unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
FROM lease_inquiries l
join {{ref('dim_date')}} d on d.date=l.lease_end_date
where reverse_schedule_order=1 and schedule_order <> 1 and l.bill_date=l.lease_end_date

)


select
financials.*
,daily_payment_local * coalesce(fx.us_exchange_rate,1) as daily_payment_usd
,daily_charge_local * coalesce(fx.us_exchange_rate,1) as daily_charge_usd
from financials
left join currency fx on financials.date = fx.date and financials.currency_code = fx.currency_code

{% if is_incremental() %}
WHERE
updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }}) 
{% endif %}