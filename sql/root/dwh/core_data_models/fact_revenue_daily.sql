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

currency as (
select * from {{ref('dim_currency')}}

UNION

select dcp.* from {{ref('dim_currency_planning')}} dcp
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
,fb.booking_modified_at
,fb.booking_modification 
,fb.currency_code
,fb.booking_id
,fb.inquiry_id
,fb.invoice_id
,fb.invoice_state
,fb.invoice_type
,fb.revenue_type
,fb.refund_state 
,pw.state
,fb.charge_local * pw.price_weight as daily_charge_local
,fb.payment_local * pw.price_weight as daily_payment_local
,pw.price_dt as date
,fb.created_at
,fb.updated_at
from {{ref('fact_revenue')}} fb 
join price_weight pw on fb.inquiry_id = pw.inquiry_id and fb.revenue_type <> 'LTR'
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
,fb.booking_modified_at
,fb.booking_modification 
,fb.currency_code
,fb.booking_id
,fb.inquiry_id
,fb.invoice_id
,fb.invoice_state
,fb.invoice_type
,fb.revenue_type
,fb.refund_state 
,pw.state
,fb.charge_local/ datediff('day',pw.check_in_dt, pw.check_out_dt) as daily_charge_local
,fb.payment_local/ datediff('day',pw.check_in_dt, pw.check_out_dt) as daily_payment_local
,d.date
,fb.created_at
,fb.updated_at
from {{ref('dim_date')}} d
join price_weight pw on to_date(d.date) >= to_date(pw.check_in_dt) and to_date(d.date) < to_date(pw.check_out_dt)
join {{ref('fact_revenue')}} fb on fb.inquiry_id = pw.inquiry_id and fb.revenue_type <> 'LTR'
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
,fb.booking_modified_at
,fb.booking_modification 
,fb.currency_code
,fb.booking_id
,fb.inquiry_id
,fb.invoice_id
,fb.invoice_state
,fb.invoice_type
,fb.revenue_type
,fb.refund_state 
,pw.state
,fb.charge_local
,fb.payment_local
,d.date
,fb.created_at
,fb.updated_at
from {{ref('dim_date')}} d
join price_weight pw on to_date(d.date) = to_date(pw.check_in_dt)
join {{ref('fact_revenue')}} fb on fb.inquiry_id = pw.inquiry_id and fb.revenue_type <> 'LTR'
where ((pw.staynight_match=0
and pw.staynights = 0)
or (pw.staynights = 0 and pw.staynights_pricing=0)))


select
financials.*
,daily_payment_local * coalesce(fx.us_exchange_rate,1) as daily_payment_usd
,daily_charge_local * coalesce(fx.us_exchange_rate,1) as daily_charge_usd
from financials
left join currency fx on financials.date = fx.date and financials.currency_code = fx.currency_code

{% if is_incremental() %}
AND
updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }}) 
{% endif %}