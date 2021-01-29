--OU4 query
with min_prices as (
select
   r.hotelid as hotel_id,
   r.checkindate as target_date,
   r.checkoutdate as check_out_date,
   date_trunc('day',r.shopdate) as shop_date,
   min(r.exclusiverate) as min_price
from {{ dwh_db }}.rategain.response r
group by 1,2,3,4
),

hotel_prices as (
select
   hotel_id,
   target_date,
   check_out_date,
   shop_date as latest_shop_date,
   min_price as last_scraped_price,
   lag(min_price,1) over (partition by hotel_id, target_date order by shop_date) as previous_scraped_price,
   lag(shop_date,1) over (partition by hotel_id, target_date order by shop_date) as previous_shop_date
from min_prices
),

last_dates as (
select
    hotelid as hotel_id,
    checkindate as target_date,
    max(date_trunc('day',shopdate)) as latest_shop_date
from {{ dwh_db }}.rategain.response
where datediff('day',shopdate,current_date)<=1
    and target_date>current_date
group by 1,2
),

price_changes as (
select
    ld.hotel_id,
    ld.target_date,
    ld.latest_shop_date,
    hp.last_scraped_price/2 as latest_ADR,
    hp.previous_scraped_price/2 as previous_adr,
    hp.previous_shop_date as previous_shop_date,
    (latest_ADR-previous_ADR)/nullif(previous_ADR,0) as price_change,
    case when (price_change=0 or price_change is NULL) then FALSE else TRUE END as price_change_bool
from last_dates ld
left join hotel_prices hp using (hotel_id, target_date, latest_shop_date)
),

mapped_hotels as (
select
    hotel_id,
    hotelname,
    city_id,
    city,
    mega_neighborhood,
    propertytype
from {{ dwh_db }}.rategain.hotellist_neighborhood
WHERE 1=1
    and city = '{{ city_name }}'
    and mega_neighborhood is not NULL
)

select
  mega_neighborhood,
  city_id,
  city,
  target_date,
  avg(previous_adr) as last_adr,
  avg(latest_adr) as current_adr,
  nvl(((current_adr-last_adr)/nullif(last_adr,0)),0) as compset_price_change,
  nvl(count(hotel_id),0) as compset_size,
  nvl(count(case when price_change_bool = TRUE then hotel_id else NULL end),0) as number_hotels_changed
from mapped_hotels mp
left join price_changes pc using (hotel_id)
group by 1,2,3,4