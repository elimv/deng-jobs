with master_lease as (
select distinct
  ml.master_lease_id
,case when len(master_lease_name)>4 and len(regexp_substr(master_lease_name,'/.*$'))=6 then substr(regexp_substr(master_lease_name,'/.*$'),3,4)
      when len(master_lease_name)=4 then master_lease_name 
      else null end::number as inquiry_id 
,ml.master_lease_name
  ,td.deposit_amount
,ml.lease_signing_date
,ml.lease_start_date
,ml.lease_end_date
,e.sonder_unit_id::number as unit_id
  from prod_repl.netsuite_public.master_lease ml
join prod_repl.netsuite_public.entity e on ml.unit_id = e.entity_id
  left join "PROD_REPL"."NETSUITE_PUBLIC"."TENANT_DETAILS" td on ml.master_lease_id=td.master_lease_id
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
  from prod_repl.netsuite_public.billing_schedule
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
  from prod_repl.netsuite_public.transactions t
  join (
    select 
      case when i.item_id = 10048 then tl.net_amount_foreign else 0 end as tax,
    case when i.item_id = 262 then tl.net_amount_foreign else 0 end as base_fee,
    tl.transaction_id,
    i.displayname
   from prod_repl.netsuite_public.transaction_lines tl left join "PROD_REPL"."NETSUITE_PUBLIC"."ITEMS" i on tl.item_id = i.item_id) tl
  on t.transaction_id = tl.transaction_id
left join prod_repl.netsuite_public.currencies c on t.currency_id = c.currency_id
  left join (select value_new, transaction_id from prod_repl.netsuite_public.system_notes where value_new ilike '%early termination%') sn on t.transaction_id=sn.transaction_id
  left join "PROD_REPL"."NETSUITE_PUBLIC"."TRANSACTION_TAX_DETAIL" tax on t.transaction_id = tax.transaction_id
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
  abs(sum(tl.tax)) as tax,
  abs(sum(tl.base_fee)) as base_fee,
  abs(sum(tl.cleaning_fee)) as cleaning_fee
  from prod_repl.netsuite_public.transactions t
  join (
    select 
      case when i.item_id = 10048 then tl.net_amount_foreign else 0 end as tax,
    case when i.item_id = 262 then tl.net_amount_foreign else 0 end as base_fee,
        case when i.item_id = 162 then tl.net_amount_foreign else 0 end as cleaning_fee,
    tl.net_amount_foreign,
    tl.transaction_id,
    i.displayname
    ,i.item_id
   from prod_repl.netsuite_public.transaction_lines tl left join "PROD_REPL"."NETSUITE_PUBLIC"."ITEMS" i on tl.item_id = i.item_id) tl
    on t.transaction_id = tl.transaction_id
left join prod_repl.netsuite_public.currencies c on t.currency_id = c.currency_id
  where transaction_type = 'Invoice'
  and tl.displayname is not null and t.master_lease_id = 1000
  group by 1,2,3,4,5
  order by trandate desc
),

credit_memo as (
  select distinct 
  t.master_lease_id, 
  t.transaction_id,
  i.displayname,
  c.symbol as currency_code,
  tl.net_amount_foreign
  from prod_repl.netsuite_public.transactions t
  join prod_repl.netsuite_public.transaction_lines tl on t.transaction_id = tl.transaction_id
  left join "PROD_REPL"."NETSUITE_PUBLIC"."ITEMS" i on tl.item_id = i.item_id
left join prod_repl.netsuite_public.currencies c on t.currency_id = c.currency_id
  where transaction_type = 'credit_memo'
)
 
select distinct
concat(ml.master_lease_id,'-',bs.transaction_id,'-',bs.bill_date) as line_item_id
,ml.master_lease_id
,ml.inquiry_id
,coalesce(i.check_in_dt,ml.lease_signing_date) as check_in_dt
,coalesce(i.check_out_dt,ml.lease_end_date) as check_out_dt
,ml.unit_id
,bs.bill_net_amount_foreign as total_bill
  ,coalesce(iv.base_fee, bs.bill_net_amount_foreign * (1-s.tax_rate)) as base_fee
  ,coalesce(iv.tax,bs.bill_net_amount_foreign * s.tax_rate) as tax
  ,coalesce(iv.cleaning_fee,0) as cleaning_fee
,bs.bill_date
  ,bs.schedule_order
,i.booked_at
,i.state

from master_lease ml
left join sales_order s on ml.master_lease_id = s.master_lease_id
left join DWH.core_data_models.fact_inquiry i on ml.inquiry_id = i.inquiry_id and i.table_source = 'lease_inquiries'
join billing_schedule bs on s.transaction_id = bs.transaction_id and bs.bill_date <=i.check_out_dt
left join invoice iv on iv.created_from_id = s.transaction_id and iv.trandate=bs.bill_date
left join credit_memo cm on cm.master_lease_id = ml.master_lease_id
order by line_item_id
;

