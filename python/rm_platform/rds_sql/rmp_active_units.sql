select
    pub.id as unit_id,
    pub.neighborhood,
    pro.neighborhood_id,
    pub.city,
    pro.city_id,
    pro.building_id,
    pub.br_count,
    pub.internal_ref,
    pub.address_adj as address,
    concat(address_adj, concat(pub.city, concat(pub.br_count, pro.sleeps))) as location_id
from flatbook.units_derived pub
inner join flatbook.units pro on pub.id = pro.id
where pub.load_timestamp = (select max(load_timestamp) from flatbook.units_derived)
    and pro.load_timestamp = (select max(load_timestamp) from flatbook.units)
    and pub.life_status in ('complete','on_boarding')
    and pro.bookable_at is not null
    and pro.corporate_sales_booking = FALSE