-- query used using flatbook source tables before cdm existed, change num param for backfill
-- this query/sql is for reference only, its not used in any job, can be used for backfill (using flatbook source tables)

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
from prod_repl.flatbook.date_pricings
),

dpc_max as
(
select
  date_pricing_id,
  max(created_at) as created_at
from prod_repl.flatbook.date_pricing_changes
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
from prod_repl.flatbook.date_pricing_changes d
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
where p.price_date >= d.snapshot_date
 and datediff(day,d.snapshot_date,p.price_date) <=366
),

target_date as
(
select
  s.snapshot_date,
  d.date as target_date
from snapshot_date s,prod_repl.core_data_models.dim_date d
where 1=1
--only interested in target_dates that are a year ahead from the as-of snapshot_date
  and datediff(day,s.snapshot_date,d.date) <=366
  and d.date >= s.snapshot_date

),

dead_units as
(
select
  a.auditable_id as unit_id,
  max(a.created_at::date) as dead_date
from prod_repl.flatbook.audits a
left join prod_repl.core_data_models.dim_unit u on u.id = a.auditable_id
where a.auditable_type = 'Unit' and a.audited_changes like '%%dead%%'
  and u.life_status = 'dead'
group by 1
),

units as
(
select distinct uc.id as unit_id,
  uc.bookable_at,
  nvl(du.dead_date,to_date('9999-12-31')) as dead_date
from prod_repl.core_data_models.dim_unit uc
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

modify_cancel as
(
select
 mc.inquiry_id,
 mc.created_at as create_timestamp,
 mc.unit_id,
 mc.new_checkin as checkin_date,
 mc.new_checkout as checkout_date,
 mc.state,
 mc.inquiry_type,
 uc.bookable_at,
 nvl(du.dead_date,to_date('9999-12-31')) as dead_date,
 mc.updated_at as updated_timestamp
from
    (
select
  inquiry_id,
  state,
  inquiry_type,
  unit_id,
  new_checkin,
  new_checkout,
  created_at,
  updated_at
from
  (
 select
  state,
  inquiry_type,
  unit_id,
  inquiry_id,
  original_checkin,
  original_checkout,
  new_checkin,
  new_checkout,
  created_at,
  updated_at,
  row_number() over (partition by unit_id, inquiry_id order by updated_at desc) as rn
 from
  (
select
 case when lower(bm.type) like '%extension%' then 'modify' else 'cancel' end state,
 i.inquiry_type,
 i.unit_id,
 bm.source_inquiry_id as inquiry_id,
 bm.original_checkin::timestamp_ntz as original_checkin,
 bm.original_checkout::timestamp_ntz as original_checkout,
 bm.new_checkin::timestamp_ntz as new_checkin,
 bm.new_checkout::timestamp_ntz as new_checkout,
 bm.created_at::timestamp_ntz as created_at,
 bm.updated_at::timestamp_ntz as updated_at
from prod_repl.flatbook.booking_modifications bm
join (select id, unit_id, 'STR' as inquiry_type from prod_repl.flatbook.inquiries
      union
      select id, unit_id, 'LTR' as inquiry_type from prod_repl.flatbook.lease_inquiries) i on bm.source_inquiry_id = i.id
where 1=1
   and (lower(bm.type) not like '%relocation%' or lower(bm.type) is null)
   ))
 where rn =1
    ) mc
join prod_repl.core_data_models.dim_unit uc on mc.unit_id = uc.id
left join dead_units du on du.unit_id = mc.unit_id
),

inquiries as
(
select
  ir.inquiry_id,
  min(ir.created_at::timestamp_ntz) as create_timestamp,
  ir.unit_id,
  ir.check_in_dt::timestamp_ntz as checkin_date,
  ir.check_out_dt::timestamp_ntz as checkout_date,
  ir.state,
  ir.inquiry_type,
  uc.bookable_at,
  nvl(du.dead_date,to_date('9999-12-31')) as dead_date,
  max(case when ir.state in ('completed','booked') then ir.booked_at::timestamp_ntz else ir.updated_at::timestamp_ntz end) as updated_timestamp
from prod_repl.core_data_models.fact_inquiry_stage ir
join prod_repl.core_data_models.dim_unit uc on ir.unit_id = uc.id
left join dead_units du on du.unit_id = ir.unit_id
group by
  ir.inquiry_id,
  ir.unit_id,
  ir.check_in_dt,
  ir.check_out_dt,
  ir.state,
  ir.inquiry_type,
  uc.bookable_at,
  du.dead_date
),

consolidate_inquiries as
(
select
 inquiry_id,
 create_timestamp,
 unit_id,
 checkin_date,
 checkout_date,
 state,
 inquiry_type,
 bookable_at,
 dead_date,
 updated_timestamp
from
(select * from inquiries union select * from modify_cancel)
),

internal_holds as
(
select
  av_status,
  unit_id,
  to_date(start_at) as start_at,
  to_date(end_at) as end_at,
  name,
  state,
  to_date(created_at) as created_at,
  to_date(updated_at) as updated_at
from
  (
select
 'internal_hold'::varchar as av_status,
 ih.unit_id,
 start_at::timestamp_ntz as start_at,
 end_at::timestamp_ntz as end_at,
 iht.name,
 ih.state,
 ih.created_at::timestamp_ntz as created_at,
 ih.updated_at::timestamp_ntz as updated_at,
 row_number() over (partition by ih.unit_id, concat(to_date(ih.start_at), to_date(ih.end_at)),ih.state order by ih.updated_at::timestamp_ntz desc) as rn
from prod_repl.flatbook.internal_holds ih
left join prod_repl.flatbook.internal_hold_types iht on iht.id = ih.internal_hold_type_id
  )
where rn =1 and state = 'live'
),

bookings as
(
select
 t.snapshot_date,
 t.target_date,
 i.inquiry_id,
 i.create_timestamp,
 i.unit_id,
 i.checkin_date,
 i.checkout_date,
 i.state,
 i.inquiry_type,
 i.bookable_at,
 i.dead_date,
 i.updated_timestamp,
 case when target_date < bookable_at or target_date > dead_date then 'U' --unit is unavailable/not ready yet for booking
      when target_date > bookable_at and target_date < dead_date and state in ('booked','completed','rented','modify') and to_timestamp_ntz(t.snapshot_date) > create_timestamp and target_date >= to_date(checkin_date) and target_date < to_date(checkout_date) then 'R' --unit reserved
      when target_date > bookable_at and target_date < dead_date and state in ('on_hold','pending','inquiry') and to_timestamp_ntz(t.snapshot_date) > create_timestamp and target_date >= to_date(checkin_date) and target_date < to_date(checkout_date) then 'B' --unit blocked
      when target_date > bookable_at and target_date < dead_date and state in ('dead') and to_timestamp_ntz(t.snapshot_date) > create_timestamp and target_date >= to_date(checkin_date) and target_date < to_date(checkout_date) then 'A' --unit available
      when target_date > bookable_at and target_date < dead_date and state in ('cancel') and to_timestamp_ntz(t.snapshot_date) > create_timestamp then 'A'
      end avail_status,
  row_number() over (partition by snapshot_date, target_date, unit_id order by inquiry_id desc, create_timestamp desc , updated_timestamp asc) as rn
from target_date t, consolidate_inquiries i
where 1=1
  and to_timestamp_ntz(target_date) >= checkin_date and to_timestamp_ntz(target_date) < checkout_date --limit to records that are within checkin checkout dates
  and to_timestamp_ntz(t.snapshot_date) > create_timestamp --as of a snapshot_date if there is no inquiry then unit considered available for target date after bookable dates
),

availabilities as
(
select
 snapshot_date,
 target_date,
 unit_id,
 bookable_at,
 dead_date,
 inquiry_type,
 avail_status
from bookings
where rn = 1
),

ds_availability as
(
select
 coalesce(t.snapshot_date,b.snapshot_date) as snapshot_date,
 t.target_date,
 t.unit_id,
 coalesce(ih.av_status,b.inquiry_type) as inquiry_type,
 case when t.target_date < t.bookable_at or t.target_date > t.dead_date then 'U' else coalesce(decode(ih.av_status,'internal_hold','B'),b.avail_status,'A') end as avail_status
from unit_target_dates t
left join availabilities b on t.snapshot_date = b.snapshot_date and t.target_date = b.target_date and t.unit_id = b.unit_id
left join internal_holds ih on t.snapshot_date >= ih.created_at and t.target_date >= ih.start_at and t.target_date <= ih.end_at-1 and t.unit_id = ih.unit_id
)


select
 concat(a.snapshot_date,'-',a.unit_id,'-',a.target_date) as primary_key,
 a.snapshot_date,
 a.unit_id,
 a.target_date,
 a.inquiry_type as status_detail,
 a.avail_status,
 p.price,
 p.date_pricing_id,
 p.created_at as price_created_at,
 p.updated_at as price_updated_at,
 current_timestamp() as dw_updated_at
from ds_availability a
left join ds_price_history p on a.snapshot_date = p.snapshot_date and a.target_date = p.target_date and a.unit_id = p.unit_id