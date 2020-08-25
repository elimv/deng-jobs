{{
    config(
        materialized='table'
)}}


with master_lease as (
select distinct
  ml.master_lease_id
  ,case when len(master_lease_name)>4 and try_to_number(substr(regexp_substr(master_lease_name,'/.*$'),3,4)) is not null then ltrim(rtrim(substr(regexp_substr(master_lease_name,'/.*$'),2,6)))
      when len(master_lease_name)=4 and master_lease_name <> 'test' then master_lease_name 
      else null end::number as inquiry_id 
,ml.master_lease_name
  ,td.deposit_amount
  ,td.tenant_details_id
,ml.lease_signing_date
,ml.lease_start_date
,ml.lease_end_date
,ml.last_modified_date
,case when ml.master_lease_id = 3485 then 6603 else e.sonder_unit_id::number end as unit_id
  from {{source('netsuite','master_lease')}} ml
left join {{source('netsuite','entity')}} e on ml.unit_id = e.entity_id
  left join {{source('netsuite','tenant_details')}} td on ml.master_lease_id=td.master_lease_id
  where ml._fivetran_deleted=FALSE
  and e._fivetran_deleted=FALSE
  and td._fivetran_deleted=FALSE
),

billing_schedule as (
select distinct
    bs.transaction_id
  ,bs.master_lease_id
  ,bill_date
  ,i.displayname
  ,i.item_id
  ,sum(bill_net_amount_foreign) as bill_net_amount_foreign
  ,row_number() over (partition by bs.transaction_id, i.item_id order by bill_date asc) as schedule_order
  ,row_number() over (partition by bs.transaction_id, i.item_id order by bill_date desc) as reverse_schedule_order
  ,lag(bill_date,-1) over (partition by bs.transaction_id, i.item_id order by bill_date desc) as last_bill_date
    ,lag(bill_date,1) over (partition by bs.transaction_id, i.item_id order by bill_date desc) as next_bill_date
  from {{source('netsuite','billing_schedule')}} bs
  left join {{source('netsuite','transaction_lines')}} tl on bs.transaction_id = tl.transaction_id and bs.transaction_line_id = tl.transaction_line_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id
  where bs._fivetran_deleted = FALSE
and bs.transaction_line_id <>0
and tl._fivetran_deleted=FALSE
    group by 1,2,3,4,5
),

sales_order as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  t.trandate,
  abs(sum(tl.tax)) as tax,
  abs(sum(tl.base_fee)) as base_fee,
  case when sum(tl.base_fee) = 0 then 0 else abs(sum(tl.tax)/sum(tl.base_fee)) end as tax_rate,
  c.symbol as currency_code
 -- ,coalesce(sn.value_new,t.status) as so_status
  from {{source('netsuite','transactions')}} t
  join (
    select 
      case when i.displayname ilike '%tax%' then tl.net_amount_foreign else 0 end as tax,
    case when i.displayname ilike '%base fee%' then tl.net_amount_foreign
         when i.displayname ilike '%base revenue%' then tl.net_amount_foreign else 0 end as base_fee,
    tl.transaction_id,
    i.displayname
   from {{source('netsuite','transaction_lines')}} tl left join {{source('netsuite','items')}} i on tl.item_id = i.item_id
   where  i._fivetran_deleted=FALSE) tl
  on t.transaction_id = tl.transaction_id
left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  left join (select value_new, transaction_id from {{source('netsuite','system_notes')}} where value_new ilike '%early termination%') sn on t.transaction_id=sn.transaction_id
  where transaction_type = 'Sales Order'
   and t.master_lease_id is not null
and displayname is not null
and t._fivetran_deleted=FALSE
  group by 1,2,3,7),
               
new_invoice as (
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
  sum(tl.net_amount_foreign) as net_amount_foreign,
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
          and t._fivetran_deleted=FALSE ) t
  join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id 
  left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  WHERE i.displayname is not null
  and i._fivetran_deleted = FALSE 
  group by 1,2,3,4,5,6,7,8,9,10,12,13

),
 
 old_invoice as (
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
  sum(tl.net_amount_foreign) as net_amount_foreign,
   i.displayname,
   i.item_id
  from (select
          t.master_lease_id, 
          t.transaction_id,
          t.created_from_id,
          t.trandate,
          row_number() over (partition by concat(t.master_lease_id,t.email) order by t.trandate asc) as schedule_order,
          row_number() over (partition by concat(t.master_lease_id,t.email) order by t.trandate desc) as reverse_schedule_order,
          lag(t.trandate,-1) over (partition by concat(t.master_lease_id,t.email) order by t.trandate desc) as last_bill_date,
          lag(t.trandate,1) over (partition by concat(t.master_lease_id,t.email) order by t.trandate desc) as next_bill_date,
          t.status,
          t.currency_id
          from {{source('netsuite','transactions')}} t
          where transaction_type = 'Invoice'
          and t.created_from_id is null
          and t._fivetran_deleted=FALSE ) t
  join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id 
  left join {{source('netsuite','currencies')}} c on t.currency_id = c.currency_id
  WHERE i.displayname is not null
  and i._fivetran_deleted = FALSE
   group by 1,2,3,4,5,6,7,8,9,10,12,13
),
                                
total_invoice as (
  select distinct 
  t.master_lease_id, 
  abs(sum(case when i.displayname ilike '%base fee%' then tl.net_amount_foreign 
               when i.displayname ilike '%base revenue%' then tl.net_amount_foreign else 0 end)) as base_fee,
  abs(sum(case when i.displayname ilike '%tax%' then tl.net_amount_foreign else 0 end)) as tax
  from {{source('netsuite','transactions')}} t
  join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
  left join {{source('netsuite','items')}} i on tl.item_id = i.item_id 
  WHERE i.displayname is not null
  and i._fivetran_deleted = FALSE
  and t.transaction_type = 'Invoice'
  and t._fivetran_deleted=FALSE
  group by 1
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
  sum(tl.net_amount_foreign) as net_amount_foreign,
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
   group by 1,2,3,4,5,6,7,8,9,10,12,13
)
 
 ,financials as (
select distinct -- some older lease were processed without sales orders
concat(coalesce(ml.master_lease_id,0),'-',coalesce(iv.transaction_id,0),'-',coalesce(iv.item_id,0),'-',coalesce(iv.trandate,'1900-01-01'), '-',coalesce(iv.status,'')) as line_item_id
,ti.base_fee as total_lease_amount
,ti.tax as total_lease_taxes
,abs(iv.net_amount_foreign) as net_amount_foreign
,iv.currency_code as currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_start_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,coalesce(iv.displayname,'oustanding bill') as item_type
,coalesce(iv.item_id,0) as item_id
,iv.schedule_order as schedule_order
,iv.reverse_schedule_order as reverse_schedule_order 
,case when coalesce(iv.last_bill_date,c.last_bill_date,iv.trandate) < i.check_in_dt then i.check_in_dt
      when coalesce(iv.last_bill_date,c.last_bill_date,iv.trandate) >= i.check_out_dt then i.check_in_dt
      else coalesce(iv.last_bill_date,c.last_bill_date,i.check_in_dt, ml.lease_start_date) end as last_bill_date
,case when iv.schedule_order = 1 then i.check_in_dt
      when iv.trandate >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when iv.trandate < i.check_in_dt then i.check_in_dt
      else iv.trandate end as bill_date
,case when coalesce(iv.next_bill_date,bs.next_bill_date,iv.trandate) >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when coalesce(iv.next_bill_date,bs.next_bill_date,iv.trandate) < i.check_in_dt then i.check_in_dt
      else coalesce(iv.next_bill_date,bs.next_bill_date,dateadd('day',-1,i.check_out_dt)) end as next_bill_date
,iv.status as invoice_state
,i.guest_account_id
,i.booking_id
,iv.transaction_id as invoice_id
,i.booked_at
,i.state
,i.table_source
,'none' as refund_state
,'lease invoice' as invoice_type 
,LEAST(ml.lease_start_date::timestamp_ntz,ml.last_modified_date::timestamp_ntz) as created_at
,ml.last_modified_date::timestamp_ntz as updated_at  

from master_lease ml
left join core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
join old_invoice iv on iv.master_lease_id = ml.master_lease_id
join total_invoice ti on ti.master_lease_id = ml.master_lease_id
left join billing_schedule bs on ml.master_lease_id = bs.master_lease_id and bs.bill_date = iv.trandate
left join (select lease_inquiry_id, payment_due_date, 
                  lead(payment_due_date,1) over (partition by concat(lease_inquiry_id, category, flex_leases_payer_id,description) order by payment_due_date desc) as last_bill_date,
                  lead(payment_due_date,1) over (partition by concat(lease_inquiry_id, category, flex_leases_payer_id,description) order by payment_due_date asc) as next_bill_date
  from flatbook.flex_leases_charges) c on ml.inquiry_id=c.lease_inquiry_id and c.payment_due_date=iv.trandate

union
   
select distinct -- leases with sales orders
concat(coalesce(ml.master_lease_id,0),'-',coalesce(iv.transaction_id,0),'-',coalesce(iv.item_id,0),'-',coalesce(iv.trandate,'1900-01-01'), '-',coalesce(iv.status,'')) as line_item_id
,s.base_fee as total_lease_amount
,s.tax as total_lease_taxes
,abs(iv.net_amount_foreign) as net_amount_foreign
,coalesce(iv.currency_code,s.currency_code) as currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_start_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,iv.displayname
,iv.item_id 
,iv.schedule_order 
,iv.reverse_schedule_order 
,case when coalesce(iv.last_bill_date,c.last_bill_date,iv.trandate) < i.check_in_dt then i.check_in_dt
      when coalesce(iv.last_bill_date,c.last_bill_date,iv.trandate) >= i.check_out_dt then i.check_in_dt
      else coalesce(iv.last_bill_date,c.last_bill_date,i.check_in_dt, ml.lease_start_date) end as last_bill_date
,case when iv.schedule_order = 1 then i.check_in_dt
      when iv.trandate >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when iv.trandate < i.check_in_dt then i.check_in_dt
      else iv.trandate end as bill_date
,case when coalesce(iv.next_bill_date,bs.next_bill_date,iv.trandate) >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when coalesce(iv.next_bill_date,bs.next_bill_date,iv.trandate) < i.check_in_dt then i.check_in_dt
      else coalesce(iv.next_bill_date,bs.next_bill_date,dateadd('day',-1,i.check_out_dt), ml.lease_end_date) end as next_bill_date
,iv.status as invoice_state
,i.guest_account_id
,i.booking_id
,iv.transaction_id as invoice_id
,i.booked_at
,i.state
,i.table_source
,'none' as refund_state
, 'lease invoice' as invoice_type 
,LEAST(ml.lease_start_date::timestamp_ntz,ml.last_modified_date::timestamp_ntz) as created_at
,ml.last_modified_date::timestamp_ntz as updated_at  

from master_lease ml
join sales_order s on ml.master_lease_id = s.master_lease_id
left join core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
join new_invoice iv on iv.created_from_id = s.transaction_id
left join billing_schedule bs on s.transaction_id = bs.transaction_id and iv.trandate=bs.bill_date
left join (select lease_inquiry_id, payment_due_date, 
                  lead(payment_due_date,1) over (partition by concat(lease_inquiry_id, category, flex_leases_payer_id,description) order by payment_due_date desc) as last_bill_date,
                  lead(payment_due_date,1) over (partition by concat(lease_inquiry_id, category, flex_leases_payer_id,description) order by payment_due_date asc) as next_bill_date
  from flatbook.flex_leases_charges) c on ml.inquiry_id=c.lease_inquiry_id and c.payment_due_date=iv.trandate

union
   
select distinct -- booked revenue not yet earned, derived from billing schedule
concat(coalesce(ml.master_lease_id,0),'-',coalesce(bs.transaction_id,0),'-',262,'-',coalesce(bs.bill_date,'1900-01-01'), '-','outstanding_bill') as line_item_id
,s.base_fee as total_lease_amount
,s.tax as total_lease_taxes
,abs(bs.bill_net_amount_foreign) as net_amount_foreign
,coalesce(iv.currency_code,s.currency_code) as currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_start_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,bs.displayname as item_type
,bs.item_id
,bs.schedule_order as schedule_order
,bs.reverse_schedule_order
,case when bs.bill_date < i.check_in_dt  then i.check_in_dt
      else coalesce(bs.bill_date,i.check_in_dt, ml.lease_start_date) end as last_bill_date
,case when bs.schedule_order = 1 then i.check_in_dt else bs.bill_date end as bill_date
,case when coalesce(bs.next_bill_date,bs.bill_date) >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      else coalesce(bs.next_bill_date,dateadd('day',-1,i.check_out_dt), ml.lease_end_date) end as next_bill_date
,'oustanding bill' as invoice_state
,i.guest_account_id
,i.booking_id
,bs.transaction_id as invoice_id
,i.booked_at
,i.state
,i.table_source
,'none' as refund_state
,'lease sales order' as invoice_type 
,LEAST(ml.lease_start_date::timestamp_ntz,ml.last_modified_date::timestamp_ntz) as created_at
,ml.last_modified_date::timestamp_ntz as updated_at  

from master_lease ml
left join sales_order s on ml.master_lease_id = s.master_lease_id
left join core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
left join billing_schedule bs on s.transaction_id = bs.transaction_id and bs.bill_date < i.check_out_dt
left join new_invoice iv on iv.created_from_id = s.transaction_id
left join old_invoice oiv on oiv.master_lease_id = ml.master_lease_id
left join total_invoice ti on ti.master_lease_id = ml.master_lease_id
left join credit_memo cm on cm.created_from_id = iv.transaction_id and iv.trandate=cm.trandate
where cm.created_from_id is null 
and (bs.bill_date > iv.trandate or bs.bill_date > oiv.trandate)
and bs.bill_date >=current_date()
   
union

select distinct -- credit memos for when a lease is terminated early and we refund a portion of the last months rent
concat(coalesce(ml.master_lease_id,0),'-',coalesce(cm.transaction_id,0),'-',coalesce(cm.item_id,0),'-',coalesce(cm.trandate,'1900-01-01'), '-',coalesce(cm.status,'')) as line_item_id
,s.base_fee as total_lease_amount
,s.tax as total_lease_taxes
,abs(cm.net_amount_foreign)*-1 as net_amount_foreign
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
,case when coalesce(iv.last_bill_date,iv.trandate) < i.check_in_dt then i.check_in_dt
      when coalesce(iv.last_bill_date,iv.trandate) >= i.check_out_dt then i.check_in_dt
      else coalesce(iv.last_bill_date,i.check_in_dt, ml.lease_start_date) end as last_bill_date
,case when iv.schedule_order = 1 then i.check_in_dt
      when iv.trandate >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when iv.trandate < i.check_in_dt then i.check_in_dt
      else iv.trandate end as bill_date
,case when coalesce(iv.next_bill_date,bs.next_bill_date,iv.trandate) >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when coalesce(iv.next_bill_date,bs.next_bill_date,iv.trandate) < i.check_in_dt then i.check_in_dt
      else coalesce(iv.next_bill_date,bs.next_bill_date,dateadd('day',-1,i.check_out_dt), ml.lease_end_date) end as next_bill_date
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
 join core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
 join new_invoice iv on iv.created_from_id = s.transaction_id
 join billing_schedule bs on s.transaction_id = bs.transaction_id and bs.bill_date =iv.trandate
 join credit_memo cm on cm.created_from_id = iv.transaction_id
where cm.created_from_id is not null

union

select distinct -- old invoice - credit memos for when a lease is terminated early and we refund a portion of the last months rent
concat(coalesce(ml.master_lease_id,0),'-',coalesce(cm.transaction_id,0),'-',coalesce(cm.item_id,0),'-',coalesce(cm.trandate,'1900-01-01'), '-',coalesce(cm.status,'')) as line_item_id
,ti.base_fee as total_lease_amount
,ti.tax as total_lease_taxes
,abs(cm.net_amount_foreign)*-1 as net_amount_foreign
,cm.currency_code
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_start_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,cm.displayname as item_type
,cm.item_id
,cm.schedule_order
,cm.reverse_schedule_order  
,case when coalesce(cm.last_bill_date,cm.trandate) < i.check_in_dt then i.check_in_dt
      when coalesce(cm.last_bill_date,cm.trandate) >= i.check_out_dt then i.check_in_dt
      else coalesce(cm.last_bill_date,dateadd('day',-1,i.check_out_dt), ml.lease_start_date) end as last_bill_date
,case when cm.schedule_order = 1 then i.check_in_dt
      when cm.trandate >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when cm.trandate < i.check_in_dt then i.check_in_dt
      else cm.trandate end as bill_date
,case when coalesce(cm.next_bill_date,bs.next_bill_date) >= i.check_out_dt then dateadd('day',-1,i.check_out_dt)
      when coalesce(cm.next_bill_date,bs.next_bill_date) < i.check_in_dt then i.check_in_dt
      else coalesce(cm.next_bill_date,bs.next_bill_date,dateadd('day',-1,i.check_out_dt), ml.lease_end_date) end as next_bill_date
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
left join core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
join total_invoice ti on ti.master_lease_id = ml.master_lease_id
join credit_memo cm on cm.master_lease_id=ml.master_lease_id
left join billing_schedule bs on ml.master_lease_id = bs.master_lease_id and bs.bill_date = cm.trandate
left join new_invoice iv on cm.created_from_id=iv.transaction_id
where iv.transaction_id is null),

netsuite_data as (
select distinct
net_amount_foreign/
case when (last_bill_date>=bill_date and bill_date>=next_bill_date) or check_in_dt=check_out_dt then 1
      when datediff('day',f.last_bill_date,f.bill_date)>0 and bill_date>=next_bill_date then datediff('day',f.last_bill_date,dateadd('day',1,f.bill_date))
      when datediff('day',f.bill_date, f.next_bill_date) > 0  and next_bill_date = dateadd('day',-1,check_out_dt) and bill_date<>next_bill_date and reverse_schedule_order=1 then datediff('day',f.bill_date, dateadd('day',1,f.next_bill_date))
      else datediff('day',f.bill_date, f.next_bill_date) end as daily_rate,
case when (last_bill_date>=bill_date and bill_date>=next_bill_date) or check_in_dt=check_out_dt then 1
      when datediff('day',f.last_bill_date,f.bill_date)>0 and bill_date>=next_bill_date then datediff('day',f.last_bill_date,dateadd('day',1,f.bill_date))
      when datediff('day',f.bill_date, f.next_bill_date) > 0  and next_bill_date = dateadd('day',-1,check_out_dt) and bill_date<>next_bill_date and reverse_schedule_order=1 then datediff('day',f.bill_date, dateadd('day',1,f.next_bill_date))
      else datediff('day',f.bill_date, f.next_bill_date) end as days
,f.*
from financials f where inquiry_id is not null
),
 
lease_inquiry_data as (
  select
    case when l.state not in ('completed','rented') then 0 
         else l.rent_paid/datediff('day',start_dt, end_dt) end as daily_rate,
    datediff('day',start_dt, end_dt)  as days,
    concat(coalesce(l.id,0),'-',coalesce(l.start_dt,'1900-01-01')) as line_item_id,
    l.rent_paid as total_lease_amount,
    0 as total_lease_taxes,
    case when l.state not in ('completed','rented') then 0 
         else l.rent_paid end as net_amount_foreign,
    currency as currency_code,
    null as master_lease_id,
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
    dateadd('day',-1,l.end_dt) as next_bill_date,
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
  left join netsuite_data li on li.inquiry_id = l.id 
  where l.id <> 8744 and 
  (booking_mode = 'instant' or coalesce(l.link_to_documents,'')<>'') and
  l.start_dt>'2019-01-01' and
  li.inquiry_id is null
  
  union

    SELECT DISTINCT
    case when l.start_dt = l.end_dt then 0 
         when l.state not in ('completed','rented') then 0 
         else l.rent_paid end/
          d.days_in_month as daily_rate,
    d.days_in_month as days,
    concat(coalesce(l.id,0),'-',coalesce(d.month_start_date,l.start_dt,'1900-01-01'))::varchar as line_item_id,
    l.rent_paid as total_lease_amount,
    0 as total_lease_taxes,
    case when l.state not in ('completed','rented') then 0 
         else (l.rent_paid/d.days_in_month) end
     *datediff('day',greatest(d.month_start_date,l.start_dt),coalesce(lead(d.month_start_date,1) over (partition by l.id order by d.month_start_date asc),l.end_dt)) 
        as net_amount_foreign,
    currency as currency_code,
    null as master_lease_id,
    l.id as inquiry_id,
    start_dt as  check_in_dt,
    end_dt as  check_out_dt,
    l.unit_id,
    'lease inquiry' as item_type,
    l.id as item_id,
    row_number() over (partition by l.id order by d.month_start_date asc) as schedule_order,
    row_number() over (partition by l.id order by d.month_start_date desc) as reverse_schedule_order,
    case when datediff('day',greatest(d.month_start_date,l.start_dt),coalesce(lead(d.month_start_date,1) over (partition by l.id order by d.month_start_date asc),l.end_dt)) = 1 
    then greatest(d.month_start_date,l.start_dt)
    else coalesce(lead(d.month_start_date,1) over (partition by l.id order by d.month_start_date desc),l.start_dt) end as last_bill_date,
    greatest(d.month_start_date,l.start_dt) as bill_date,
    coalesce(lead(d.month_start_date,1) over (partition by l.id order by d.month_start_date asc),dateadd('day',-1,l.end_dt)) as next_bill_date,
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
  left join netsuite_data li on li.inquiry_id = l.id
  join (select distinct month_start_date, days_in_month from core_data_models.dim_date) d on d.month_start_date between date_trunc('month',l.start_dt) and date_trunc('month',dateadd('day',-1,l.end_dt))
  where l.id <> 8744 and 
  coalesce(l.link_to_documents,'')='' and
  l.start_dt>'2019-01-01' and
  booking_mode = 'manual' and
  li.inquiry_id is null
  
  union

      SELECT
   case when ml.start_dt = ml.end_dt then 0 
       when ml.state not in ('completed','rented','dead') then 0
        else coalesce(l.amount,ml.rent_paid, 0) end/ case when l.lease_inquiry_id is null and datediff('day',ml.start_dt, dateadd('day',-1,ml.end_dt)) = 0 then 1 
             when l.lease_inquiry_id is null and datediff('day',ml.start_dt, dateadd('day',-1,ml.end_dt)) <> 0 then datediff('day',ml.start_dt, dateadd('day',-1,ml.end_dt))
             when datediff('day',case when l.payment_due_date = ml.end_dt then ml.start_dt else l.payment_due_date end,
             coalesce(lead(l.payment_due_date,1) over (partition by concat(ml.id, coalesce(l.category,'none'), coalesce(l.flex_leases_payer_id,1), coalesce(l.description,'none')) order by l.payment_due_date asc),ml.end_dt))<= 0 then 1
             else datediff('day',case when l.payment_due_date = ml.end_dt then ml.start_dt else l.payment_due_date end,
             coalesce(lead(l.payment_due_date,1) over (partition by concat(ml.id, coalesce(l.category,'none'), coalesce(l.flex_leases_payer_id,1), coalesce(l.description,'none')) order by l.payment_due_date asc),ml.end_dt)) end
          as daily_rate,
    case when l.lease_inquiry_id is null and datediff('day',ml.start_dt, dateadd('day',-1,ml.end_dt)) = 0 then 1 
             when l.lease_inquiry_id is null and datediff('day',ml.start_dt, dateadd('day',-1,ml.end_dt)) <> 0 then datediff('day',ml.start_dt, dateadd('day',-1,ml.end_dt))
             when datediff('day',case when l.payment_due_date = ml.end_dt then ml.start_dt else l.payment_due_date end,
             coalesce(lead(l.payment_due_date,1) over (partition by concat(ml.id, coalesce(l.category,'none'), coalesce(l.flex_leases_payer_id,1),coalesce(l.description,'none')) order by l.payment_due_date asc),ml.end_dt)) <= 0 then 1
             else datediff('day',case when l.payment_due_date = ml.end_dt then ml.start_dt else l.payment_due_date end,
             coalesce(lead(l.payment_due_date,1) over (partition by concat(ml.id, coalesce(l.category,'none'), coalesce(l.flex_leases_payer_id,1),coalesce(l.description,'none')) order by l.payment_due_date asc),ml.end_dt)) end as days,
    concat(coalesce(ml.id,0), coalesce(l.category,'none'), coalesce(l.flex_leases_payer_id,0), coalesce(l.description,'none'),'-',coalesce(l.payment_due_date,ml.start_dt,'1900-01-01'))::varchar as line_item_id,
    coalesce(ml.rent_paid,0) as total_lease_amount,
    sum(coalesce(l.tax,0)) over (partition by ml.id) as total_lease_taxes,
    case when ml.state not in ('completed','rented','dead') then 0 
         else coalesce(l.amount,ml.rent_paid,0) end as net_amount_foreign,
    coalesce(ml.currency,c.currency) as currency_code,
    null as master_lease_id,
    ml.id as inquiry_id,
    ml.start_dt as  check_in_dt,
    ml.end_dt as  check_out_dt,
    ml.unit_id,
    coalesce(l.category,'rent') as item_type,
    concat(ml.id, l.flex_leases_payer_id) as item_id,
    row_number() over (partition by concat(ml.id, l.category, l.flex_leases_payer_id,l.description) order by l.payment_due_date asc) as schedule_order,
    row_number() over (partition by concat(ml.id, l.category, l.flex_leases_payer_id,l.description) order by l.payment_due_date desc) as reverse_schedule_order,
    case when datediff('day',l.payment_due_date, ml.end_dt) <=1 then l.payment_due_date else coalesce(lead(l.payment_due_date,1) over (partition by concat(ml.id, l.category, l.flex_leases_payer_id,l.description) order by l.payment_due_date desc),ml.start_dt) end as last_bill_date,
    case when l.payment_due_date = ml.end_dt then ml.start_dt else coalesce(l.payment_due_date,ml.start_dt) end as bill_date,
    coalesce(lead(l.payment_due_date::timestamp_ntz,1) over (partition by concat(ml.id, coalesce(l.category,'none'), coalesce(l.flex_leases_payer_id,1),coalesce(l.description,'none')) order by l.payment_due_date asc),
      dateadd('day',-1,ml.end_dt::timestamp_ntz)) as next_bill_date,
    'closed' as invoice_state,
    ml.account_id as guest_account_id,
    ml.id::text as booking_id,
    ml.id as invoice_id,
    ml.created_at as booked_at,
    ml.state,
    'lease_inquiries' as table_source,
    'none'  as refund_state,
    'lease inquiry' as invoice_type,
    ml.created_at,
    ml.updated_at
  from (select 
        sum(amount) as amount
        ,flex_leases_payer_id
        ,case when payment_due_date < l.start_dt then l.start_dt 
              when payment_due_date > l.end_dt then l.end_dt
              else payment_due_date end as payment_due_date
        ,c.unit_id
        ,lease_inquiry_id
        ,c.category
        ,c.description
        ,tax
   from flatbook.flex_leases_charges c
   join flatbook.lease_inquiries l on c.lease_inquiry_id = l.id     
        where ((c.category = 'utilities' and c.payment_due_date >= l.start_dt) or c.category <> 'utilities')
        group by 2,3,4,5,6,7,8
        having sum(coalesce(amount,0))<>0
       ) l
  right join flatbook.lease_inquiries ml on l.lease_inquiry_id = ml.id
  right join flatbook.cities c ON ml.city = c.name
  
  where ml.id not in (8744, 3956, 3204) and -- one of these is a data entry error, and the other 2 are missed in the de-duplication filter because the payment due_date is one day off
  ml.start_dt <= '2019-01-01'
  
  ) 


select * from netsuite_data 
union
select l.* from lease_inquiry_data l 
left join netsuite_data li on li.inquiry_id = l.inquiry_id and date_trunc('month',li.bill_date)=date_trunc('month',l.bill_date)
where  li.inquiry_id is null

