select
    h.target_date,
    nvl(c.id,-1) as id,
    nvl(p.neighborhood,'NULL') as neighborhood,
    nvl(p.bedrooms,0) as bedrooms,
    nvl(p.max_guests,0) as max_guests,
    nvl(sum(case when h.status in ('R') then h.price_native end),0) as adr,
    nvl(count(case when h.status in ('R') then 1 end),0) AS booked,
    nvl(count(case when h.status in ('R','A') then 1 end),0) AS bookable
from {{ dwh_db }}.airdna.historic_bookings h
left join {{ dwh_db }}.airdna.daily_properties_new_latest p ON h.property_id = split_part(p.property_id, '-', 2)
left join {{ prod_repl_db }}.flatbook.cities c ON p.city =
    (case when c.name = 'New York City' then 'New York'
          when c.name = 'Washington D.C.' then 'Washington'
          else c.name end)
where 1=1
    and p.listing_type = 'Entire home/apt'
    and h.target_date > '2018-01-01'
    and h.status in ('R','A')
group by
 h.target_date,
 c.id,
 p.neighborhood,
 p.bedrooms,
 p.max_guests
