{{
    config(
        materialized='table'
)}}


with master_lease as (
select distinct
  ml.master_lease_id
  ,case when len(master_lease_name)>4 and try_to_number(substr(regexp_substr(master_lease_name,'/.*$'),3,4)) is not null then ltrim(rtrim(substr(regexp_substr(master_lease_name,'/.*$'),2,6)))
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
left join {{source('netsuite','entity')}} e on ml.unit_id = e.entity_id
  left join {{source('netsuite','tenant_details')}} td on ml.master_lease_id=td.master_lease_id
  where ml._fivetran_deleted=FALSE
  and e._fivetran_deleted=FALSE
  and td._fivetran_deleted=FALSE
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
and _fivetran_deleted=FALSE
    group by 1,3
),

sales_order as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  t.trandate,
  abs(sum(tl.tax)) as tax,
  abs(sum(tl.base_fee)) as base_fee,
  case when sum(tl.base_fee) = 0 then 0 else abs(sum(tl.tax)/sum(tl.base_fee)) end as tax_rate,
  c.symbol as currency_code,
    case when sn.value_new is null then t.status else sn.value_new end as so_status
  from {{source('netsuite','transactions')}} t
  join (
    select 
      case when i.item_id = 10048 then tl.net_amount_foreign else 0 end as tax,
    case when i.item_id = 262 then tl.net_amount_foreign else 0 end as base_fee,
    tl.transaction_id,
    i.displayname
   from {{source('netsuite','transaction_lines')}} tl left join {{source('netsuite','items')}} i on tl.item_id = i.item_id
   where  i._fivetran_deleted=FALSE) tl
  on t.transaction_id = tl.transaction_id
left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  left join (select value_new, transaction_id from {{source('netsuite','system_notes')}} where value_new ilike '%early termination%') sn on t.transaction_id=sn.transaction_id
  left join {{source('netsuite','transaction_tax_detail')}} tax on t.transaction_id = tax.transaction_id
  where transaction_type = 'Sales Order'
   and t.master_lease_id is not null
and displayname is not null
and tax._fivetran_deleted=FALSE
and t._fivetran_deleted=FALSE
  group by 1,2,3,7,8),

invoice as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  t.created_from_id,
  t.trandate,
  t.schedule_order,
  t.reverse_schedule_order,
  t.last_bill_date,
  t.next_bill_date,
  t.status,
  c.symbol as currency_code,
  tl.net_amount_foreign,
   i.displayname,
   i.item_id
  from (select
          t.master_lease_id, 
          t.transaction_id,
          t.created_from_id,
          t.trandate,
          row_number() over (partition by t.created_from_id order by t.trandate asc) as schedule_order,
          row_number() over (partition by t.created_from_id order by t.trandate desc) as reverse_schedule_order,
          lag(t.trandate,-1) over (partition by t.created_from_id order by t.trandate desc) as last_bill_date,
          lag(t.trandate,1) over (partition by t.created_from_id order by t.trandate desc) as next_bill_date,
          t.status,
          t.currency_id
          from {{source('netsuite','transactions')}} t
          where transaction_type = 'Invoice'
          and t.created_from_id is not null
          and t._fivetran_deleted=FALSE) t
  join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id 
  left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  WHERE i.displayname is not null
  and i._fivetran_deleted = FALSE
),

credit_memo as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  t.created_from_id,
  t.trandate,
  t.schedule_order,
  t.reverse_schedule_order,
  t.last_bill_date,
  t.next_bill_date,
  t.status,
  c.symbol as currency_code,
  tl.net_amount_foreign,
   i.displayname,
   i.item_id
  from (select
          t.master_lease_id, 
          t.transaction_id,
          t.created_from_id,
          t.trandate,
          row_number() over (partition by t.created_from_id order by t.trandate asc) as schedule_order,
          row_number() over (partition by t.created_from_id order by t.trandate desc) as reverse_schedule_order,
          lag(t.trandate,-1) over (partition by t.created_from_id order by t.trandate desc) as last_bill_date,
          lag(t.trandate,1) over (partition by t.created_from_id order by t.trandate desc) as next_bill_date,
          t.status,
          t.currency_id
          from {{source('netsuite','transactions')}} t
          where transaction_type = 'Credit Memo'
          and t.created_from_id is not null 
    and t._fivetran_deleted = FALSE) t
  join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id 
  left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  WHERE i.displayname is not null
  and i._fivetran_deleted = FALSE
),
 
 financials as (
select distinct
concat(coalesce(ml.master_lease_id,0),'-',coalesce(iv.transaction_id,bs.transaction_id,0),'-',coalesce(iv.item_id,0),'-',coalesce(iv.trandate,bs.bill_date,'1900-01-01'), '-',coalesce(iv.status,'')) as line_item_id
,s.base_fee as total_lease_amount
,s.tax as total_lease_taxes
,abs(coalesce(iv.net_amount_foreign , bs.bill_net_amount_foreign)) as net_amount_foreign
,coalesce(iv.currency_code,s.currency_code) as currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_start_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,coalesce(iv.displayname,'oustanding bill') as item_type
,coalesce(iv.item_id,0) as item_id
,coalesce(iv.schedule_order, bs.schedule_order) as schedule_order
,coalesce(iv.reverse_schedule_order, bs.reverse_schedule_order) as reverse_schedule_order 
,case when iv.transaction_id is null then coalesce(bs.last_bill_date,i.check_in_dt, ml.lease_start_date)
      else coalesce(iv.last_bill_date,i.check_in_dt, ml.lease_start_date) end as last_bill_date
,coalesce(iv.trandate,bs.bill_date) as bill_date
,case when iv.transaction_id is null then coalesce(bs.next_bill_date,i.check_out_dt, ml.lease_end_date)
      else coalesce(iv.next_bill_date,i.check_out_dt, ml.lease_end_date) end as next_bill_date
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
left join billing_schedule bs on s.transaction_id = bs.transaction_id and bs.bill_date <=i.check_out_dt
left join invoice iv on iv.created_from_id = s.transaction_id 
left join credit_memo cm on cm.created_from_id = iv.transaction_id and iv.trandate=cm.trandate
where cm.created_from_id is null

union

select distinct
concat(coalesce(ml.master_lease_id,0),'-',coalesce(cm.transaction_id,bs.transaction_id,0),'-',coalesce(cm.item_id,0),'-',coalesce(cm.trandate,bs.bill_date,'1900-01-01'), '-',coalesce(cm.status,'')) as line_item_id
,s.base_fee as total_lease_amount
,s.tax as total_lease_taxes
,abs(cm.net_amount_foreign) as net_amount_foreign
,coalesce(cm.currency_code,s.currency_code) as currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_start_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,cm.displayname as item_type
,cm.item_id
,iv.schedule_order
,iv.reverse_schedule_order  
,iv.last_bill_date as last_bill_date
,cm.trandate as bill_date
,coalesce(i.check_out_dt,ml.lease_end_date) as next_bill_date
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
 join invoice iv on iv.created_from_id = s.transaction_id and iv.trandate=s.trandate
 join credit_memo cm on cm.created_from_id = iv.transaction_id and iv.trandate=cm.trandate
where cm.created_from_id is not null),
netsuite_data as (
select distinct
net_amount_foreign/
case when master_lease_id = 4772 then 1 --cancellation penalty that wasn't processed accurately
      when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',check_in_dt,check_out_dt)
      when (schedule_order = 1 or f.next_bill_date=f.bill_date) and f.check_in_dt<>f.bill_date then datediff('day',f.check_in_dt,f.bill_date)
      when schedule_order = 1 and f.check_in_dt=f.bill_date then datediff('day',f.bill_date,f.next_bill_date)
      when reverse_schedule_order=1 and f.bill_date=f.check_out_dt then 1
      when reverse_schedule_order=1 and f.bill_date<>f.check_out_dt then datediff('day',f.bill_date, f.check_out_dt) 
      else datediff('day',f.bill_date, f.next_bill_date) end as daily_rate,
case  when master_lease_id = 4772 then 1 --cancellation penalty that wasn't processed accurately
      when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',check_in_dt,check_out_dt)
      when (schedule_order = 1 or f.next_bill_date=f.bill_date) and f.check_in_dt<>f.bill_date then datediff('day',f.check_in_dt,f.bill_date)
      when schedule_order = 1 and f.check_in_dt=f.bill_date then datediff('day',f.bill_date,f.next_bill_date)
      when reverse_schedule_order=1 and f.bill_date=f.check_out_dt then 1
      when reverse_schedule_order=1 and f.bill_date<>f.check_out_dt then datediff('day',f.bill_date, f.check_out_dt) 
      else datediff('day',f.bill_date, f.next_bill_date) end as days
,f.*
from financials f
),
lease_inquiry_data as (
  select
    l.rent_paid/datediff('day',start_dt, end_dt) as daily_rate,
    datediff('day',start_dt, end_dt)  as days,
    concat(coalesce(l.id,0),'-',coalesce(l.start_dt,'1900-01-01')) as line_item_id,
    l.rent_paid as total_lease_amount,
    0 as total_lease_taxes,
    l.rent_paid as net_amount_foreign,
    currency as currency_code,
    l.id as master_lease_id,
    l.id as inquiry_id,
    start_dt as  check_in_dt,
    end_dt as  check_out_dt,
    l.unit_id,
    'lease inquiry' as item_type,
    l.id as item_id,
    1 as schedule_order,
    1 as reverse_schedule_order,
    l.start_dt as last_bill_date,
    l.start_dt as bill_date,
    l.end_dt as next_bill_date,
    'closed' as invoice_state,
    l.account_id as guest_account_id,
    l.id::text as booking_id,
    l.id as invoice_id,
    l.created_at as booked_at,
    l.state,
    'lease_inquiries' as table_source,
    'none'  as refund_state,
    'lease inquiry' as invoice_type,
    l.created_at,
    l.updated_at
  from flatbook.lease_inquiries l
  left join "PROD_REPL"."NETSUITE_MODELED"."FACT_LEASE_INQUIRIES" li on li.inquiry_id = l.id
  where l.state in ('completed','rented')
  and li.inquiry_id is null
  and l.created_at <= '2019-09-01' -- inquiries greater that this date should come from netsuite
  order by l.created_at
)
select * from netsuite_data
union
select * from lease_inquiry_data

