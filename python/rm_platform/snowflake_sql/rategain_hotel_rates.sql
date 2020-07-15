with latest_exchange as (
    select
       ci.id as city_id,
       ci.name as city,
       c.base,
       c.target,
       c.rate
    from {{ prod_repl_db }}.flatbook.currency_exchange_rates c
    join (select
        c.base,
        c.target,
        max(date) as latest
    from {{ prod_repl_db }}.flatbook.currency_exchange_rates c
    group by 1,2) b on c.base = b.base and c.target = b.target and c.date = b.latest
    join {{ prod_repl_db }}.flatbook.cities ci on c.base = ci.currency
    where c.target = 'USD'
),

rategain_hotel_rates as (
  select
      r.hotelid as hotel_id,
      r.exclusiverate * (case when e.rate is not null then e.rate else 1 end) as exclusive_rate,
      r.availability,
      r.checkindate as checkin_date,
      r.checkoutdate as checkout_date,
      h.starrating as star_rating,
      n.mega_neighborhood,
      rcm.sonder_city_id as city_id
  from {{ dwh_db }}.rategain.response r
  join {{ dwh_db }}.rategain.hotellist h on r.hotelid = h.hotelid
  join {{ rmp_db }}.rm_platform.mega_neighborhood_rategain_hotel n on  r.hotelid = n.hotel_id
  join {{ dwh_db }}.rategain.rategain_city_mapping rcm on n.city_id = rcm.rategain_city_id
  left join latest_exchange e on rcm.sonder_city_id = e.city_id
  join {{ dwh_db }}.rategain.comparable_hotel_roomtype chr on r.hotelid = chr.hotel_id and r.mappedroomtype = chr.comp_roomtype,
  (select hotelid, checkindate, websiteid, max(to_date(shopdate)) as max_shopdate from {{ dwh_db }}.rategain.response where checkindate >= to_date(current_date) group by 1,2,3) as r_max,
  (select r.requestid, r.schedulerid from {{ dwh_db }}.rategain.requestheader r join {{ dwh_db }}.rategain.schedulerinfo s on r.schedulerid = s.schedulerid where s.purpose = 'RMP') as rmp
  where to_date(r.shopdate) = r_max.max_shopdate
  and r.hotelid = r_max.hotelid
  and r.websiteid = r_max.websiteid
  and r.checkindate = r_max.checkindate
  and r.requestid = rmp.requestid
  and r.isactive = true
)

select
    hotel_id,
    city_id,
    mega_neighborhood,
    checkin_date,
    checkout_date,
    star_rating,
    min(exclusive_rate/datediff(day,checkin_date, checkout_date)) as min_rate
from rategain_hotel_rates
where exclusive_rate > 0 and availability = 'AV'
group by 1,2,3,4,5,6
