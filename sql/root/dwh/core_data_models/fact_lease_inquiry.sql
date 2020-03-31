{{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

with billing_schedule as (
select distinct
  transaction_id
  ,sum(bill_net_amount_foreign) as bill_net_amount_foreign
  ,bill_date
  ,row_number() over (partition by transaction_id order by bill_date asc) as schedule_order
  ,row_number() over (partition by transaction_id order by bill_date desc) as reverse_schedule_order
  ,lag(bill_date,-1) over (partition by transaction_id order by bill_date desc) as last_bill_date
    ,lag(bill_date,1) over (partition by transaction_id order by bill_date desc) as next_bill_date
  from "PROD_REPL"."NETSUITE_PUBLIC"."BILLING_SCHEDULE"
  where _fivetran_deleted = FALSE
and transaction_line_id <>0
    group by 1,3
),

currency as (
select * from {{ref('dim_currency')}}

UNION

select dcp.* from {{ref('dim_currency_planning')}} dcp
left join {{ref('dim_currency')}} dc on dcp.date=dc.date and dcp.currency_code=dc.currency_code
where dc.date is null 
)

select distinct
concat(ml.master_lease_id,'-',bs.bill_date) as primary_key
,ml.master_lease_id
,case when len(master_lease_name)>4 and len(regexp_substr(master_lease_name,'/.*$'))=6 then substr(regexp_substr(master_lease_name,'/.*$'),3,4)
      when len(master_lease_name)=4 then master_lease_name 
      else null end::number as flex_lease_id 
,ml.master_lease_name
,ml.lease_signing_date
,ml.lease_start_date
,ml.lease_end_date
,e.sonder_unit_id::number as unit_id
,bs.bill_net_amount_foreign
,bs.bill_net_amount_foreign * fx.us_exchange_rate as bill_amount_usd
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
,bs.bill_net_amount_foreign/
case when schedule_order = 1 and reverse_schedule_order=1 then datediff('day',ml.lease_start_date,ml.lease_end_date)
      when schedule_order = 1 and ml.lease_start_date<>bs.bill_date then datediff('day',ml.lease_start_date,bs.bill_date)
      when schedule_order = 1 and ml.lease_start_date=bs.bill_date then datediff('day',bs.bill_date,bs.next_bill_date)
      when reverse_schedule_order=1 and bs.bill_date=ml.lease_end_date then 1
      when reverse_schedule_order=1 and bs.bill_date<>ml.lease_end_date then datediff('day',bs.bill_date, ml.lease_end_date) 
      else datediff('day',bs.bill_date, bs.next_bill_date) end as daily_rate
 ,ml.last_modified_date     
from "PROD_REPL"."NETSUITE_PUBLIC"."MASTER_LEASE" ml
join "PROD_REPL"."NETSUITE_PUBLIC"."ENTITY" e on ml.unit_id = e.entity_id
join (select distinct master_lease_id, transaction_id, currency_id from "PROD_REPL"."NETSUITE_PUBLIC"."TRANSACTIONS" where transaction_type = 'Sales Order') t on ml.master_lease_id = t.master_lease_id
join billing_schedule bs on t.transaction_id = bs.transaction_id
join "PROD_REPL"."NETSUITE_PUBLIC"."TRANSACTION_LINES" tl on t.transaction_id = tl.transaction_id
left join "PROD_REPL"."NETSUITE_PUBLIC"."CURRENCIES" c on t.currency_id = c.currency_id 
left join currency fx on fx.currency_code=c.symbol and fx.date = bs.bill_date

{% if is_incremental() %}
WHERE
ml.last_modified_date ::timestamp_ntz > (select dateadd('day',-1,max(last_modified_date::timestamp_ntz)) from {{ this }} t) 
{% endif %}

