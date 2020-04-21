{{
    config(
        materialized='table'
)}}
  

with master_lease as (
select distinct
  ml.master_lease_id
  ,case when len(master_lease_name)>4 and try_to_number(substr(regexp_substr(master_lease_name,'/.*$'),3,4)) is not null then substr(regexp_substr(master_lease_name,'/.*$'),3,4)
      when len(master_lease_name)=4 then master_lease_name 
      else null end::number as inquiry_id 
,ml.master_lease_name
  ,td.deposit_amount
,ml.lease_signing_date
,ml.lease_start_date
,ml.lease_end_date
,ml.last_modified_date
,e.sonder_unit_id::number as unit_id
  from {{source('netsuite','master_lease')}} ml
join {{source('netsuite','entity')}} e on ml.unit_id = e.entity_id
  left join {{source('netsuite','tenant_details')}} td on ml.master_lease_id=td.master_lease_id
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

sales_order as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  abs(sum(tl.tax)) as tax,
  abs(sum(tl.base_fee)) as base_fee,
  abs(sum(tl.tax)/sum(tl.base_fee)) as tax_rate,
  c.symbol as currency_code,
    case when sn.value_new is null then t.status else sn.value_new end as so_status
  from {{source('netsuite','transactions')}} t
  join (
    select 
      case when i.item_id = 10048 then tl.net_amount_foreign else 0 end as tax,
    case when i.item_id = 262 then tl.net_amount_foreign else 0 end as base_fee,
    tl.transaction_id,
    i.displayname
   from {{source('netsuite','transaction_lines')}} tl left join {{source('netsuite','items')}} i on tl.item_id = i.item_id) tl
  on t.transaction_id = tl.transaction_id
left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  left join (select value_new, transaction_id from {{source('netsuite','system_notes')}} where value_new ilike '%early termination%') sn on t.transaction_id=sn.transaction_id
  left join {{source('netsuite','transaction_tax_detail')}} tax on t.transaction_id = tax.transaction_id
  where transaction_type = 'Sales Order'
   and t.master_lease_id is not null
and displayname is not null
  group by 1,2,6,7
  having sum(tl.base_fee)<0
order by t.master_lease_id),

invoice as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  t.created_from_id,
  t.trandate,
  c.symbol as currency_code,
    tl.net_amount_foreign,
    i.displayname,
    i.item_id,
  t.status
  from {{source('netsuite','transactions')}} t
   join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id 
left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  where transaction_type = 'Invoice'
  and i.displayname is not null
),

credit_memo as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  t.created_from_id,
  t.trandate,
  i.displayname,
  i.item_id,
  c.symbol as currency_code,
  tl.net_amount_foreign,
  t.status
  from {{source('netsuite','transactions')}} t
  left join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id
left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  where t.transaction_type = 'Credit Memo'
  and displayname is not null
)
 
select distinct
concat(ml.master_lease_id,'-',bs.transaction_id,'-',iv.item_id,'-',bs.bill_date, '-',coalesce(iv.status,'')) as line_item_id
,abs(sum(coalesce(iv.net_amount_foreign , bs.bill_net_amount_foreign))) as net_amount_foreign
,abs(sum(coalesce(iv.net_amount_foreign , bs.bill_net_amount_foreign)))/
case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as daily_rate
,case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as days
,iv.currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_signing_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,coalesce(iv.displayname,'oustanding bill') as item_type
,iv.item_id
,bs.schedule_order
,bs.reverse_schedule_order  
,coalesce(bs.last_bill_date, ml.lease_start_date) as last_bill_date
,bs.bill_date
,coalesce(bs.next_bill_date, ml.lease_end_date) as next_bill_date
,coalesce(iv.status, 'oustanding bill') as invoice_state
,i.guest_account_id
,i.booking_id
,iv.transaction_id as invoice_id
,i.booked_at
,i.state
,i.table_source
,'none' as refund_state
,case when iv.created_from_id is not null then 'lease invoice'
      else 'lease sales order' end as invoice_type 
,LEAST(ml.lease_start_date::timestamp_ntz,ml.last_modified_date::timestamp_ntz) as created_at
,ml.last_modified_date::timestamp_ntz as updated_at  

from master_lease ml
left join sales_order s on ml.master_lease_id = s.master_lease_id
left join prod_repl.core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
join billing_schedule bs on s.transaction_id = bs.transaction_id and bs.bill_date <=i.check_out_dt
left join invoice iv on iv.created_from_id = s.transaction_id and iv.trandate=bs.bill_date
left join credit_memo cm on cm.created_from_id = iv.transaction_id and iv.trandate=cm.trandate
where cm.created_from_id is null
 group by 1,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28

union

select distinct
concat(ml.master_lease_id,'-',bs.transaction_id,'-',cm.item_id,'-',bs.bill_date,'-',coalesce(cm.status,'')) as line_item_id
,abs(sum(cm.net_amount_foreign)) as net_amount_foreign
,abs(sum(cm.net_amount_foreign))/
case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as daily_rate
,case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as days
,cm.currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_signing_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,cm.displayname as item_type
,cm.item_id
,bs.schedule_order
,bs.reverse_schedule_order  
,coalesce(bs.last_bill_date, ml.lease_start_date) as last_bill_date
,bs.bill_date
,coalesce(bs.next_bill_date, ml.lease_end_date) as next_bill_date
,cm.status as invoice_state
,i.guest_account_id
,i.booking_id
,cm.transaction_id as invoice_id
,i.booked_at
,i.state
,i.table_source
,cm.status as refund_state
,'credit memo' invoice_type 
,LEAST(ml.lease_start_date::timestamp_ntz,ml.last_modified_date::timestamp_ntz) as created_at
,ml.last_modified_date::timestamp_ntz as updated_at  

from master_lease ml
 join sales_order s on ml.master_lease_id = s.master_lease_id
 join prod_repl.core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
join billing_schedule bs on s.transaction_id = bs.transaction_id and bs.bill_date <=i.check_out_dt
 join invoice iv on iv.created_from_id = s.transaction_id and iv.trandate=bs.bill_date
 join credit_memo cm on cm.created_from_id = iv.transaction_id and iv.trandate=cm.trandate
where cm.created_from_id is not null
 group by 1,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28
