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
,bp.inquiry_id
,count(bp.price_dt) over (partition by bp.inquiry_id) as staynights_pricing
,datediff('day',i.check_in_dt,i.check_out_dt) as staynights
,i.check_in_dt
,i.check_out_dt
,i.state
,case when count(bp.price_dt) over (partition by bp.inquiry_id) <>  datediff('day',i.check_in_dt,i.check_out_dt) then 0 else 1 end as staynight_match
from {{source('flatbook','booking_pricings')}} bp
join {{source('flatbook','inquiries')}} i on bp.inquiry_id = i.id)

select 
concat(fb.line_item_id, fb.inquiry_id, pw.price_dt) as primary_key
,fb.line_item_id
,fb.item_type
,fb.inquiry_id
,pw.state
,pw.price_dt
,fb.updated_timestamp
,fb.gross_total_local * pw.price_weight as daily_gross
from {{ref('fact_inquiry_bill')}} fb 
join price_weight pw on fb.inquiry_id = pw.inquiry_id
where pw.staynight_match=1
and abs(pw.total)>0.05

UNION

select distinct
concat(fb.line_item_id, fb.inquiry_id, d.date) as primary_key
,fb.line_item_id
,fb.item_type
,fb.inquiry_id
,pw.state
,d.date as price_dt
,fb.updated_timestamp
,fb.gross_total_local/ datediff('day',check_in_dt, check_out_dt) as daily_gross
from {{ref('dim_date')}} d
join price_weight pw on to_date(d.date) >= to_date(pw.check_in_dt) and to_date(d.date) < to_date(pw.check_out_dt)
join {{ref('fact_inquiry_bill')}} fb on fb.inquiry_id = pw.inquiry_id
where (pw.staynight_match=0
or abs(pw.total)<0.05)

{% if is_incremental() %}
WHERE
fb.updated_timestamp::timestamp_ntz > (select max(updated_timestamp::timestamp_ntz) from {{ this }}) 
{% endif %}