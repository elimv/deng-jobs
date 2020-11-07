{{
    config(
        materialized="table",
        schema = "staging"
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
,datediff('day',i.check_in_dt,dateadd('day',-1,i.check_out_dt)) as staynights
,i.check_in_dt
,i.check_out_dt
,i.state
,case when datediff('day',i.check_in_dt,dateadd('day',-1,i.check_out_dt)) = 0 then 0
      when count(bp.price_dt) over (partition by bp.inquiry_id) <>  datediff('day',i.check_in_dt,dateadd('day',-1,i.check_out_dt)) then 0
      when sum(case when (bp.price_dt not between i.check_in_dt and dateadd('day',-1,i.check_out_dt)) 
                     then 0 else 1 end) over (partition by bp.inquiry_id)
                      /datediff('day',i.check_in_dt,dateadd('day',-1,i.check_out_dt)) <> 1 then 0
      else 1 end as staynight_match
from {{source('flatbook','booking_pricings')}} bp
right join (select distinct 
              id
             ,check_in_dt
             ,check_out_dt
             ,state
  from {{source('flatbook','inquiries')}}) i on i.id=bp.inquiry_id),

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
,fb.payment_plan_present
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
,fb.line_item_id::varchar as line_item_id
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
,fb.payment_plan_present
,fb.charge_local/ datediff('day',pw.check_in_dt, pw.check_out_dt) as daily_charge_local
,fb.payment_local/ datediff('day',pw.check_in_dt,pw.check_out_dt) as daily_payment_local
,d.date
,fb.created_at
,fb.updated_at
from {{ref('dim_date')}} d
join price_weight pw on to_date(d.date) >= to_date(pw.check_in_dt) and to_date(d.date) < to_date(pw.check_out_dt)
join {{ref('fact_revenue')}} fb on fb.inquiry_id = pw.inquiry_id and fb.table_source = 'inquiries'
where (pw.staynight_match=0
or abs(pw.total)<0.05)
and pw.staynights > 0

UNION

select distinct
concat(fb.line_item_id, fb.inquiry_id, d.date) as primary_key
,fb.line_item_id::varchar as line_item_id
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
,fb.payment_plan_present
,fb.charge_local
,fb.payment_local
,d.date
,fb.created_at
,fb.updated_at
from {{ref('dim_date')}} d
join price_weight pw on to_date(d.date) = to_date(pw.check_in_dt)
join {{ref('fact_revenue')}} fb on fb.inquiry_id = pw.inquiry_id and fb.table_source = 'inquiries'
where ((pw.staynight_match=0
and pw.staynights <= 0)
or (pw.staynights <= 0 and pw.staynights_pricing<=0))

UNION -- leases are treated differently

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id::varchar as line_item_id
,l.item_type
,l.guest_account_id
,coalesce(i.unit_id,l.unit_id) as unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,i.payment_plan_present
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
from prod_repl.netsuite_modeled.fact_lease_inquiries l
left join {{ref('fact_inquiry_stage')}} i on l.inquiry_id = i.inquiry_id and i.table_source='lease_inquiries'
join {{ref('dim_date')}} d on d.date = l.bill_date
  where (last_bill_date>=bill_date and bill_date>=next_bill_date)

UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id::varchar as line_item_id
,l.item_type
,l.guest_account_id
,coalesce(i.unit_id,l.unit_id) as unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,i.payment_plan_present
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
FROM prod_repl.netsuite_modeled.fact_lease_inquiries l
left join {{ref('fact_inquiry_stage')}} i on l.inquiry_id = i.inquiry_id and i.table_source='lease_inquiries'
join {{ref('dim_date')}} d on d.date >= l.last_bill_date and d.date <= l.bill_date
  where (l.last_bill_date<l.bill_date and l.bill_date>=l.next_bill_date) 
  or datediff('day',l.last_bill_date,l.bill_date)>0 and l.bill_date>=l.next_bill_date
 
UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id::varchar as line_item_id
,l.item_type
,l.guest_account_id
,coalesce(i.unit_id,l.unit_id) as unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,i.payment_plan_present
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
FROM prod_repl.netsuite_modeled.fact_lease_inquiries l
left join {{ref('fact_inquiry_stage')}} i on l.inquiry_id = i.inquiry_id and i.table_source='lease_inquiries'
join {{ref('dim_date')}} d on d.date >= l.bill_date and d.date < l.next_bill_date
  where bill_date<next_bill_date

UNION

SELECT
concat(l.line_item_id, l.inquiry_id, d.date) as primary_key
,l.line_item_id::varchar as line_item_id
,l.item_type
,l.guest_account_id
,coalesce(i.unit_id,l.unit_id) as unit_id
,l.booked_at
,l.currency_code
,l.inquiry_id
,l.invoice_id
,l.invoice_state
,l.invoice_type
,l.table_source
,l.refund_state 
,l.state as inquiry_state
,i.payment_plan_present
,l.daily_rate as charge_local
,case when d.date > current_date then 0
      else l.daily_rate end as payment_local
,d.date 
,l.created_at
,l.updated_at
FROM prod_repl.netsuite_modeled.fact_lease_inquiries l
left join {{ref('fact_inquiry_stage')}} i on l.inquiry_id = i.inquiry_id and i.table_source='lease_inquiries'
join {{ref('dim_date')}} d on d.date = l.next_bill_date
  where next_bill_date = dateadd('day',-1,l.check_out_dt)
  and bill_date<>next_bill_date
  and reverse_schedule_order=1

UNION --STR inquiry adjustment total check_in<date<check_out

SELECT
   concat(-999, i.inquiry_id, d.date) as primary_key
  ,'-999'::varchar as line_item_id
  ,case when i.event_detail = 'base_negative' then i.event_detail else 'base_adjustment' end as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-999 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'base_negative' then i.event_detail else 'base_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.base_local_adj,0) - coalesce(i.base_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_charge_local
  ,(coalesce(i.base_local_adj,0) - coalesce(i.base_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) >= i.check_in_dt::date and to_date(d.date::date) < i.check_out_dt::date
     where i.check_in_dt::date<>i.check_out_dt::date 
     and coalesce(i.base_local_adj,0) - coalesce(i.base_local,0) <> 0

UNION --STR inquiry adjustment taxes check_in<date<check_out

SELECT
   concat(-991, i.inquiry_id, d.date, '-taxes') as primary_key
  ,'-991'::varchar as line_item_id
  ,case when i.event_detail = 'tax_negative' then i.event_detail else 'tax_adjustment' end as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-991 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'tax_negative' then i.event_detail else 'tax_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.taxes_local_adj,0) - coalesce(i.taxes_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_charge_local
  ,(coalesce(i.taxes_local_adj,0) - coalesce(i.taxes_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) >= i.check_in_dt::date and to_date(d.date::date) < i.check_out_dt::date
     where i.check_in_dt::date<>i.check_out_dt::date
     and coalesce(i.taxes_local_adj,0) - coalesce(i.taxes_local,0) <> 0

UNION --STR inquiry adjustment cleaning check_in<date<check_out

SELECT
   concat(-992, i.inquiry_id, d.date, '-cleaning') as primary_key
  ,'-992'::varchar as line_item_id
  ,case when i.event_detail = 'cleaning_negative' then i.event_detail else 'cleaning_adjustment' end as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-992 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'cleaning_negative' then i.event_detail else 'cleaning_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.cleaning_local_adj,0) - coalesce(i.cleaning_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_charge_local
  ,(coalesce(i.cleaning_local_adj,0) - coalesce(i.cleaning_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) >= i.check_in_dt::date and to_date(d.date::date) < i.check_out_dt::date
     where i.check_in_dt::date<>i.check_out_dt::date
     and coalesce(i.cleaning_local_adj,0) - coalesce(i.cleaning_local,0) <> 0

UNION --STR inquiry adjustment channel_commission check_in<date<check_out

SELECT
   concat(-993, i.inquiry_id, d.date, '-channel_commission') as primary_key
  ,'-993'::varchar as line_item_id
  ,'channel_commission_adjustment' as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-993 as invoice_id
  ,'paid' as invoice_state
  ,'channel_commission_adjustment' as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.channel_commission_local_adj*-1,0) - coalesce(i.channel_commission_local*-1,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_charge_local
  ,(coalesce(i.channel_commission_local_adj*-1,0) - coalesce(i.channel_commission_local*-1,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) >= i.check_in_dt::date and to_date(d.date::date) < i.check_out_dt::date
     where i.check_in_dt::date<>i.check_out_dt::date
     and coalesce(i.channel_commission_local_adj,0) - coalesce(i.channel_commission_local,0) <> 0

UNION --STR inquiry adjustment discounts check_in<date<check_out

SELECT
   concat(-994, i.inquiry_id, d.date, '-discounts') as primary_key
  ,'-994'::varchar as line_item_id
  ,'discounts_adjustment' as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-994 as invoice_id
  ,'paid' as invoice_state
  ,'discounts_adjustment' as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.discounts_local_adj*-1,0) - coalesce(i.discounts_local*-1,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_charge_local
  ,(coalesce(i.discounts_local_adj*-1,0) - coalesce(i.discounts_local*-1,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) >= i.check_in_dt::date and to_date(d.date::date) < i.check_out_dt::date
     where i.check_in_dt::date<>i.check_out_dt::date
     and coalesce(i.discounts_local_adj,0) - coalesce(i.discounts_local,0) <> 0

UNION --STR inquiry adjustment hospitality discounts check_in<date<check_out

SELECT
   concat(-994, i.inquiry_id, d.date, '-hospitality_discount') as primary_key
  ,'-994'::varchar as line_item_id
  ,'hospitality_discount_adjustment' as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-994 as invoice_id
  ,'paid' as invoice_state
  ,'hospitality_discount_adjustment' as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.hospitality_discount_local_adj*-1,0) - coalesce(i.hospitality_discount_local*-1,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_charge_local
  ,(coalesce(i.hospitality_discount_local_adj*-1,0) - coalesce(i.hospitality_discount_local*-1,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) >= i.check_in_dt::date and to_date(d.date::date) < i.check_out_dt::date
     where i.check_in_dt::date<>i.check_out_dt::date
     and coalesce(i.hospitality_discount_local_adj,0) - coalesce(i.hospitality_discount_local,0) <> 0

UNION --STR inquiry adjustment incidentals check_in<date<check_out

SELECT
   concat(-995, i.inquiry_id, d.date, '-incidentals') as primary_key
  ,'-995'::varchar as line_item_id
  ,case when i.event_detail = 'incidentals_negative' then i.event_detail else 'incidentals_adjustment' end as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-995 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'incidentals_negative' then i.event_detail else 'incidentals_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.incidentals_local_adj,0) - coalesce(i.incidentals_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_charge_local
  ,(coalesce(i.incidentals_local_adj,0) - coalesce(i.incidentals_local,0))/datediff('day',i.check_in_dt,i.check_out_dt) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) >= i.check_in_dt::date and to_date(d.date::date) < i.check_out_dt::date
     where i.check_in_dt::date<>i.check_out_dt::date
     and coalesce(i.incidentals_local_adj,0) - coalesce(i.incidentals_local,0) <> 0

UNION --STR inquiry adjustment total check_in=date=check_out

SELECT
   concat(-999, i.inquiry_id, d.date) as primary_key
  ,'-999'::varchar as line_item_id
  ,case when i.event_detail = 'base_negative' then i.event_detail else 'base_adjustment' end as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-999 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'base_negative' then i.event_detail else 'base_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.base_local_adj,0) - coalesce(i.base_local,0)) as daily_charge_local
  ,(coalesce(i.base_local_adj,0) - coalesce(i.base_local,0)) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
     ON to_date(d.date::date) = i.check_in_dt::date where i.check_in_dt::date=i.check_out_dt::date
     and coalesce(i.base_local_adj,0) - coalesce(i.base_local,0) <> 0

UNION --STR inquiry adjustment taxes check_in=date=check_out

SELECT
   concat(-991, i.inquiry_id, d.date, '-taxes') as primary_key
  ,'-991'::varchar as line_item_id
  ,case when i.event_detail = 'tax_negative' then i.event_detail else 'tax_adjustment' end item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-991 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'tax_negative' then i.event_detail else 'tax_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.taxes_local_adj,0) - coalesce(i.taxes_local,0)) as daily_charge_local
  ,(coalesce(i.taxes_local_adj,0) - coalesce(i.taxes_local,0)) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
      ON to_date(d.date::date) = i.check_in_dt::date where i.check_in_dt::date=i.check_out_dt::date
      and coalesce(i.taxes_local_adj,0) - coalesce(i.taxes_local,0) <> 0

UNION --STR inquiry adjustment cleaning check_in=date=check_out

SELECT
   concat(-992, i.inquiry_id, d.date, '-cleaning') as primary_key
  ,'-992'::varchar as line_item_id
  ,case when i.event_detail = 'cleaning_negative' then i.event_detail else 'cleaning_adjustment' end as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-992 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'cleaning_negative' then i.event_detail else 'cleaning_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.cleaning_local_adj,0) - coalesce(i.cleaning_local,0)) as daily_charge_local
  ,(coalesce(i.cleaning_local_adj,0) - coalesce(i.cleaning_local,0)) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
      ON to_date(d.date::date) = i.check_in_dt::date where i.check_in_dt::date=i.check_out_dt::date
      and coalesce(i.cleaning_local_adj,0) - coalesce(i.cleaning_local,0) <> 0

UNION --STR inquiry adjustment channel_commission check_in=date=check_out

SELECT
   concat(-993, i.inquiry_id, d.date, '-channel_commission') as primary_key
  ,'-993'::varchar as line_item_id
  ,'channel_commission_adjustment' as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-993 as invoice_id
  ,'paid' as invoice_state
  ,'channel_commission_adjustment' as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.channel_commission_local_adj*-1,0) - coalesce(i.channel_commission_local*-1,0)) as daily_charge_local
  ,(coalesce(i.channel_commission_local_adj*-1,0) - coalesce(i.channel_commission_local*-1,0)) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
      ON to_date(d.date::date) = i.check_in_dt::date where i.check_in_dt::date=i.check_out_dt::date
      and coalesce(i.channel_commission_local_adj,0) - coalesce(i.channel_commission_local,0) <> 0

UNION --STR inquiry adjustment discounts check_in=date=check_out

SELECT
   concat(-994, i.inquiry_id, d.date, '-discounts') as primary_key
  ,'-994'::varchar as line_item_id
  ,'discounts_adjustment' as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-994 as invoice_id
  ,'paid' as invoice_state
  ,'discounts_adjustment' as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.discounts_local_adj*-1,0) - coalesce(i.discounts_local*-1,0)) as daily_charge_local
  ,(coalesce(i.discounts_local_adj*-1,0) - coalesce(i.discounts_local*-1,0)) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
      ON to_date(d.date::date) = i.check_in_dt::date where i.check_in_dt::date=i.check_out_dt::date
      and coalesce(i.discounts_local_adj,0) - coalesce(i.discounts_local,0) <> 0

UNION --STR inquiry adjustment hospitality discount check_in=date=check_out

SELECT
   concat(-994, i.inquiry_id, d.date, '-hospitality_discount') as primary_key
  ,'-994'::varchar as line_item_id
  ,'hospitality_discount_adjustment' as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-994 as invoice_id
  ,'paid' as invoice_state
  ,'hospitality_discount_adjustment' as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.hospitality_discount_local_adj*-1,0) - coalesce(i.hospitality_discount_local*-1,0)) as daily_charge_local
  ,(coalesce(i.hospitality_discount_local_adj*-1,0) - coalesce(i.hospitality_discount_local*-1,0)) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
      ON to_date(d.date::date) = i.check_in_dt::date where i.check_in_dt::date=i.check_out_dt::date
      and coalesce(i.hospitality_discount_local_adj,0) - coalesce(i.hospitality_discount_local,0) <> 0

UNION --STR inquiry adjustment incidentals check_in=date=check_out

SELECT
   concat(-995, i.inquiry_id, d.date, '-incidentals') as primary_key
  ,'-995'::varchar as line_item_id
  ,case when i.event_detail = 'incidentals_negative' then i.event_detail else 'incidentals_adjustment' end as item_type
  ,i.guest_account_id
  ,i.unit_id
  ,coalesce(i.cancelled_date,i.parent_inquiry_booked_at, i.booked_at) as booked_at
  ,i.currency_code
  ,i.inquiry_id
  ,-995 as invoice_id
  ,'paid' as invoice_state
  ,case when i.event_detail = 'incidentals_negative' then i.event_detail else 'incidentals_adjustment' end as invoice_type
  ,i.table_source
  ,'none' as refund_state
  ,i.state
  ,i.payment_plan_present
  ,(coalesce(i.incidentals_local_adj,0) - coalesce(i.incidentals_local,0)) as daily_charge_local
  ,(coalesce(i.incidentals_local_adj,0) - coalesce(i.incidentals_local,0)) as daily_payment_local
  ,d.date
  ,i.event_timestamp as created_at
  ,i.updated_at
FROM {{ref('dim_date')}} d
JOIN (SELECT
       i.guest_account_id,
       i.unit_id,
       i.updated_at,
       i.cancelled_date,
       i.payment_plan_present,
       ia.*
      FROM {{ref('fact_inquiry_adjustment')}} ia
      JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and i.table_source=ia.table_source) i
      ON to_date(d.date::date) = i.check_in_dt::date where i.check_in_dt::date=i.check_out_dt::date
      and coalesce(i.incidentals_local_adj,0) - coalesce(i.incidentals_local,0) <> 0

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