{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

with snapshot_date as
(
select to_date(current_date()) as snapshot_date from dual
),

--backfill cte
/*
select
  dateadd(
    day,
    '-' || row_number() over (order by null),
    dateadd(day, '+1', current_date())
  ) as snapshot_date
from table (generator(rowcount => 1000))
*/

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
from pricing p, snapshot_date d
),

target_date as
(
select
  current_date as snapshot_date,
  d.date as target_date
from {{ref('dim_date')}} d
where 1=1
--  only interested in target_dates that are a year ahead from the as-of snapshot_date
--  and datediff(day,current_date,d.date) <=366
--  and d.date >= current_date
),

dead_units as
(
select
  a.auditable_id as unit_id,
  max(a.created_at::date) as dead_date
from {{source('flatbook','audits')}} a
left join {{ref('dim_unit')}} u on u.id = a.auditable_id
where a.auditable_type = 'Unit' and a.audited_changes like '%%dead%%'
  and u.life_status = 'dead'
group by 1
),

units as
(
select distinct uc.id as unit_id,
  uc.bookable_at,
  nvl(du.dead_date,to_date('9999-12-31')) as dead_date
from {{ref('dim_unit')}} uc
left join dead_units du on uc.id = du.unit_id
),


unit_target_dates as
(
select
 snapshot_date,
 target_date,
 unit_id,
 bookable_at,
 dead_date
from units, target_date
),

dim_unit_calendar_daily as
(
select
  current_date as snapshot_date,
  date as target_date,
  unit_id,
  date_status_id||'-'||date_status||'-'||date_status_derived as status_detail,
  case when lower(date_status_derived) in ('st_booked','lt_booked') then 'R' -- reserved
       when lower(date_status_derived) in ('Partner','Employee','internal_hold') then 'B' -- blocked
       when lower(date_status_derived) in ('st_available','lt_available') then 'A' -- available
       when lower(date_status_derived) in ('not available') then 'U' -- unavailable
       else 'O' end as avail_status                                 -- other unmapped i.e its a bug if happens, needs attention
from {{ref('dim_unit_calendar_daily')}}
where date between current_date - 731 and current_date + 731
)

select
 concat(a.unit_id,'-',a.target_date) as primary_key,
 a.unit_id,
 a.target_date,
 a.status_detail,
 a.avail_status,
 p.price,
 p.date_pricing_id,
 p.created_at as price_created_at,
 p.updated_at as price_updated_at
from dim_unit_calendar_daily a
left join ds_price_history p on a.target_date = p.target_date and a.unit_id = p.unit_id
where 1=1
 and p.price is not null
 and p.target_date between current_date - 731 and current_date + 731 -- each snapshot contains 2 yrs td prior/further from current_date
