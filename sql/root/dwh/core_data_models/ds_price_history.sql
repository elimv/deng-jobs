{{
    config(
        materialized='incremental',
        unique_key='primary_key' 
    )
}}

with avail_stat as
(
select 
 date,
 unit_id,
 rental_type,
 status,
 status_id
from {{ref('dim_unit_calendar')}}
),

dp as
(
select
 id as date_pricing_id,
 unit_id,
 price_dt as price_date,
 price,
 created_at,
 updated_at
from {{source('flatbook', 'date_pricings')}}
),

dpc_max as
(
select
  date_pricing_id,
  max(created_at) as created_at
from {{source('flatbook', 'date_pricing_changes')}}
group by date_pricing_id
),

dpc as
(
select
 d.date_pricing_id,
 d.unit_id,
 d.price_date,
 d.price,
 d.created_at,
 d.updated_at
from {{source('flatbook', 'date_pricing_changes')}} d
join dpc_max m ON d.date_pricing_id = m.date_pricing_id and d.created_at = m.created_at
),

pricing as
(
select 
    coalesce(old.date_pricing_id,new.date_pricing_id) as date_pricing_id,
    coalesce(old.unit_id,new.unit_id) as unit_id,
    to_date(coalesce(old.price_date,new.price_date)) as price_date,
    greatest(new.price,old.price) as price, /* opted for greatest() with assumption/bias that price updates for a unit intend to maximize revenue through price increase */
    least(new.created_at,old.created_at) as created_at,
    greatest(new.updated_at,old.updated_at) as updated_at
from dpc new
full outer join dp old on new.date_pricing_id = old.date_pricing_id and new.unit_id = old.unit_id and new.price_date = old.price_date  
),

dates as 
( 
select to_date(current_date()) as snapshot_date from dual
),

ds_price_history as
(
select
 d.snapshot_date,
 p.date_pricing_id,
 p.unit_id,
 p.price_date as target_date,
 p.price,
 p.created_at,
 p.updated_at
from pricing p, dates d
where p.price_date >= d.snapshot_date
),

ds_availability as
(
select
 d.snapshot_date,
 a.unit_id,
 a.date as target_date,
 a.rental_type,
 a.status as status_detail,
 a.status_id,
 case when a.status in ('st_booked','lt_booked','partner_booked','employee_booked') then 'R'
      when a.status in ('internal_hold') then 'B'
      when a.status in ('available') then 'A' else 'A' end as status  
from avail_stat a, dates d
where a.date >= d.snapshot_date
)

select
 concat(a.snapshot_date,'-',a.unit_id,'-',a.target_date) as primary_key,
 a.snapshot_date,
 a.unit_id,
 a.target_date,
 a.rental_type,
 a.status_detail,
 a.status,
 p.price,
 p.date_pricing_id,
 p.created_at as price_created_at,
 p.updated_at as price_updated_at,
 current_timestamp() as dw_updated_at
from ds_availability a
left join ds_price_history p on a.snapshot_date = p.snapshot_date and a.target_date = p.target_date and a.unit_id = p.unit_id
where 1=1
--only interested in target_dates that are a year ahead from the as-of snapshot_date
 and datediff(day,a.snapshot_date,a.target_date) <=366 

{% if is_incremental() %}
  and a.snapshot_date::date > (select max(snapshot_date::date) from {{ this }} ) 
{% endif %}
