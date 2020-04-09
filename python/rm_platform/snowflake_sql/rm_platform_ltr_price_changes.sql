with unit_ids as (
  select
    u.id,
    b.internal_ref as internal_ref,
    u.br_count,
    n.mega_neighborhood,
    u.city_id,
    date_trunc('day',u.bookable_at)::date as bookable_at
  from prod_repl.flatbook_public.units u
    join prod_repl.flatbook_public.buildings b on u.building_id = b.id
    join dwh.rategain.active_units_neighborhood n on u.id = n.unit_id
  where u.life_status in ('complete','on_boarding')
        and u.bookable_at is not null
        and u.corporate_sales_booking = false
),
latest_exchange as (
    select
       ci.id as city_id,
       ci.name as city,
       c.base,
       c.target,
       c.rate
    from prod_repl.flatbook_public.currency_exchange_rates c
    join (
        select c.base,c.target,max(date) as latest
        from prod_repl.flatbook_public.currency_exchange_rates c
        group by 1,2) b on c.base = b.base and c.target = b.target and c.date = b.latest
    join prod_repl.flatbook_public.cities ci on c.base = ci.currency
    where c.target = 'USD'),
rategain_hotel_rates as (
  select
      r.hotelid as hotel_id,
      r.exclusiverate * (case when e.rate is not null then e.rate else 1 end) as exclusive_rate,
      r.availability,
      r.checkindate as checkin_date,
      r.checkoutdate as checkout_date,
      h.starrating as star_rating,
      n.mega_neighborhood,
      rcm.sonder_city_id as city_id,
      current_date as snapshot_date
  from dwh.rategain.response r
  join dwh.rategain.hotellist h on r.hotelid = h.hotelid
  join rm_platform.rm_platform.mega_neighborhood_rategain_hotel n on  r.hotelid = n.hotel_id
  join dwh.rategain.rategain_city_mapping rcm on n.city_id = rcm.rategain_city_id
  left join latest_exchange e on rcm.sonder_city_id = e.city_id
  join unit_ids u on u.mega_neighborhood = n.mega_neighborhood and u.city_id = rcm.sonder_city_id
  join dwh.rategain.comparable_hotel_roomtype chr
      on r.hotelid = chr.hotel_id and r.mappedroomtype = chr.comp_roomtype,
  (select hotelid, checkindate, websiteid, max(to_date(shopdate)) as max_shopdate from dwh.rategain.response where checkindate >= to_date(current_date) group by 1,2,3) as r_max,
  (select r.requestid, r.schedulerid from dwh.rategain.requestheader r join dwh.rategain.schedulerinfo s on r.schedulerid = s.schedulerid where s.purpose = 'RMP') as rmp
  where to_date(r.shopdate) = r_max.max_shopdate
  and r.hotelid = r_max.hotelid
  and r.websiteid = r_max.websiteid
  and r.checkindate = r_max.checkindate
  and r.requestid = rmp.requestid
  and r.isactive = true
  and r.checkindate <= '2020-07-01'
),
min_rates as (
  select
      rg.mega_neighborhood,
      rg.hotel_id,
      rg.checkin_date,
      min(rg.exclusive_rate/datediff(day,rg.checkin_date, rg.checkout_date)) as min_rate
  from rategain_hotel_rates rg
  where rg.exclusive_rate > 0
      and rg.availability = 'AV'
      and rg.checkin_date >= current_date
      and rg.checkin_date <= '2020-07-01'
  group by 1,2,3
),
hotel_rates as (
  select
    mega_neighborhood,
    checkin_date as check_in_date,
    round(median(min_rate),2) as rate
from min_rates
group by 1,2
),
comp_set as (
  select
    u.internal_ref, u.br_count,u.mega_neighborhood, cs.*,
    row_number() over (partition by cs.sonder_ucid order by cs.sonder_ucid) as rcnt
    from rm_platform.rm_platform.competitive_set cs
        join unit_ids u on cs.unit_id = u.id
   where distance_meters * 0.00062137 <= 2),
comp_set_agg as (
  select
    target_date,
    cs.internal_ref,
    cs.br_count,
    cs.mega_neighborhood,
    sum(case when ((is_occupied = 1) and (is_available = 1)) then price else 0 end) as sum_booked_price,
    sum(case when ((is_occupied = 1) and (is_available = 1)) then 1 else 0 end) as count_booked_units,
    sum(case when ((is_occupied = 0) and (is_available = 1)) then price else 0 end) as sum_unbooked_price,
    sum(case when ((is_occupied = 0) and (is_available = 1)) then 1 else 0 end) as count_unbooked_units,
    sum(is_available) as sum_is_available
    from rm_platform.rm_platform.competitive_calendars cc
  join comp_set cs on cs.unit_id = cc.unit_id and cs.sonder_ucid = cc.sonder_ucid
  where rcnt = 1
    and status != 'B'
    and target_date >= current_date
    and target_date <= '2020-07-01'
  group by 1,2,3,4),
comp_metrics as (
  select
    target_date,
    internal_ref,
    br_count,
    mega_neighborhood,
    round((case when count_unbooked_units > 0 then sum_unbooked_price/count_unbooked_units else 0 end),2) as comp_unbooked_adr,
    zeroifnull(count_booked_units) AS comp_booked_units_count,
    zeroifnull(count_unbooked_units) AS comp_unbooked_units_count
  from comp_set_agg),
sonder_agg as (
  select
    target_date,
    ui.internal_ref,
    ui.br_count,
    ui.mega_neighborhood,
    sum(case when ui.bookable_at <= target_date then availability_t_0*occupancy_t_0*price end) as sum_price_occupied,
    sum(case when ui.bookable_at <= target_date then availability_t_0*(1-occupancy_t_0)*price end) as sum_price_available,
    sum(case when ui.bookable_at <= target_date then occupancy_t_0 end) as total_occupancy_t_0,
    sum(case when ui.bookable_at <= target_date then availability_t_0 end) as total_availability_t_0,
    count(distinct uoc.unit_id) as units
  from rm_platform.rm_platform.unit_occupancy_calendar uoc
    join prod_repl.flatbook_public.date_pricings dp on uoc.unit_id = dp.unit_id and uoc.target_date = dp.price_dt
    join unit_ids ui on uoc.unit_id = ui.id
  where uoc.unit_id in (select id from unit_ids)
  and uoc.data_freshness = (select max(data_freshness) as data_freshness from rm_platform.rm_platform.unit_occupancy_calendar)
  and target_date >= current_date
  and target_date <= '2020-07-01'
  group by 1,2,3,4),
sonder_metrics as (
  select
    target_date,
    internal_ref,
    br_count,
    mega_neighborhood,
    round((case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end),2) as sonder_unbooked_adr,
    total_occupancy_t_0 AS sonder_booked_units_count,
    total_availability_t_0-total_occupancy_t_0 AS sonder_unbooked_units_count
  from sonder_agg
  having units >=10),
comp_ratio_overview as (
  select
  sm.target_date,
  datediff('day',current_date, sm.target_date) as dba,
  sm.internal_ref,
  sm.br_count,
  sm.mega_neighborhood,
  sonder_unbooked_adr,
  comp_unbooked_adr,
  h.rate as hotel_unbooked_adr,
  comp_booked_units_count,
  comp_unbooked_units_count,
  sonder_booked_units_count,
  sonder_unbooked_units_count
from sonder_metrics sm
    join comp_metrics cm on sm.target_date = cm.target_date and sm.br_count = cm.br_count and sm.internal_ref = cm.internal_ref
    join hotel_rates h on sm.target_date = h.check_in_date and sm.mega_neighborhood = h.mega_neighborhood
),
available_units as (
  select
      c.name as city,
      u.city_id,
      u.building_id,
      aun.mega_neighborhood,
      b.internal_ref,
      u.br_count,
      p.unit_id,
      p.target_date
  from prod_repl.dashboards.price_histories_new p
     join prod_repl.flatbook_public.units u on p.unit_id = u.id
     join prod_repl.flatbook_public.buildings b on u.building_id = b.id
     join prod_repl.flatbook_public.cities c on b.city_id = c.id
     left join dwh.rategain.active_units_neighborhood aun on u.id = aun.unit_id
  where p.snapshot_date >= dateadd('day',-1,current_date)
      and p.status = 'available_days'
      and p.target_date <= '2020-07-01'),
price_overview as (
  select
    a.br_count as beds,
    a.internal_ref,
    a.unit_id,
    a.city_id,
    a.building_id,
    a.target_date,
    datediff('day',current_date,a.target_date) as dba,
    cr.hotel_unbooked_adr,
    cr.comp_unbooked_adr,
    cr.sonder_unbooked_adr,
    (case when cr.hotel_unbooked_adr > 0 then cr.sonder_unbooked_adr/cr.hotel_unbooked_adr else 0 end) as hotel_ratio,
    (case when cr.comp_unbooked_adr > 0 then cr.sonder_unbooked_adr/cr.comp_unbooked_adr else 0 end) as airbnb_ratio,
    b.blackout_date,
    ra.*
  from available_units a
      join comp_ratio_overview cr on a.internal_ref = cr.internal_ref and a.br_count = cr.br_count and a.mega_neighborhood = cr.mega_neighborhood and a.target_date = cr.target_date
      join "RM_PLATFORM"."RM_PLATFORM"."COMP_PRICE_RATIO_AUTOMATION" ra on a.internal_ref = ra.building_internal_ref
        and a.br_count = ra.br_count and cr.dba >= ra.dba_lower_bound and cr.dba < ra.dba_upper_bound
      left join "RM_PLATFORM"."RM_PLATFORM"."AUTOMATION_BLACKOUT_DATES" b on a.target_date = b.blackout_date and a.br_count = b.br_count and a.internal_ref = b.building_internal_ref
)
select
    p.unit_id,
    p.target_date,
    round((case when p.comp_key = 'Hotel' and p.hotel_ratio > p.hotel_max_ratio and (p.hotel_unbooked_adr * (p.hotel_max_ratio - 0.1*(p.hotel_max_ratio - p.hotel_min_ratio))) > p.price_min then (p.hotel_unbooked_adr * (p.hotel_max_ratio - 0.1*(p.hotel_max_ratio - p.hotel_min_ratio)))
          when p.comp_key = 'Hotel' and p.hotel_ratio > p.hotel_max_ratio and (p.hotel_unbooked_adr * (p.hotel_max_ratio - 0.1*(p.hotel_max_ratio - p.hotel_min_ratio))) < p.price_min then p.price_min
          when p.comp_key = 'Hotel' and p.hotel_ratio < p.hotel_min_ratio and (p.hotel_unbooked_adr * (p.hotel_min_ratio + 0.1*(p.hotel_max_ratio - p.hotel_min_ratio))) > p.price_min then (p.hotel_unbooked_adr * (p.hotel_min_ratio + 0.1*(p.hotel_max_ratio - p.hotel_min_ratio)))
          when p.comp_key = 'Hotel' and p.hotel_ratio < p.hotel_min_ratio and (p.hotel_unbooked_adr * (p.hotel_min_ratio + 0.1*(p.hotel_max_ratio - p.hotel_min_ratio))) < p.price_min then p.price_min
          when p.comp_key = 'Airbnb' and p.airbnb_ratio > p.airbnb_max_ratio and (p.comp_unbooked_adr * (p.airbnb_max_ratio - 0.1*(p.airbnb_max_ratio - p.airbnb_min_ratio))) > p.price_min then (p.comp_unbooked_adr * (p.airbnb_max_ratio - 0.1*(p.airbnb_max_ratio - p.airbnb_min_ratio)))
          when p.comp_key = 'Airbnb' and p.airbnb_ratio > p.airbnb_max_ratio and (p.comp_unbooked_adr * (p.airbnb_max_ratio - 0.1*(p.airbnb_max_ratio - p.airbnb_min_ratio))) < p.price_min then p.price_min
          when p.comp_key = 'Airbnb' and p.airbnb_ratio < p.airbnb_min_ratio and (p.comp_unbooked_adr * (p.airbnb_min_ratio + 0.1*(p.airbnb_max_ratio - p.airbnb_min_ratio))) > p.price_min then (p.comp_unbooked_adr * (p.airbnb_min_ratio + 0.1*(p.airbnb_max_ratio - p.airbnb_min_ratio)))
          when p.comp_key = 'Airbnb' and p.airbnb_ratio < p.airbnb_min_ratio and (p.comp_unbooked_adr * (p.airbnb_min_ratio + 0.1*(p.airbnb_max_ratio - p.airbnb_min_ratio))) < p.price_min then p.price_min end),0) as price,
    p.city_id,
    p.building_id,
    p.beds
from price_overview p
where p.hotel_ratio !=0 and p.airbnb_ratio !=0
    and p.blackout_date is null
group by 1,2,3,4,5,6
having price is not null