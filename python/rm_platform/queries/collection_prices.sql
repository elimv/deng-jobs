with collection_units as (
  select
    c.id as collection_id,
    c.internal_ref as collection_ref,
    l.internal_ref as unit_ref,
    u.id as unit_id,
    b.internal_ref as building_internal_ref,
    ci.id as city_id,
    li.created_at,
    max(l._fivetran_synced) as latest_sync
from {{ prod_repl_db }}.otautomate_public.listables l
    join {{ prod_repl_db }}.flatbook.units u on l.internal_ref = u.internal_ref
    join {{ prod_repl_db }}.flatbook.buildings b on u.building_id = b.id
    join {{ prod_repl_db }}.flatbook.cities ci on b.city_id = ci.id
    join {{ prod_repl_db }}.otautomate_public.representations r on  l.id = r.listable_id
    join {{ prod_repl_db }}.otautomate_public.collections c on r.collection_id= c.id
    join {{ prod_repl_db }}.otautomate_public.collections_listings cl on cl.collection_id = c.id
    join {{ prod_repl_db }}.otautomate_public.listings li on cl.listing_id = li.id
where li.active = 'TRUE'
    and l.active = 'TRUE'
    and r._fivetran_deleted is null
    and li.deleted = 'FALSE'
    and li._fivetran_deleted is null
    and li.type = 'Listings::Expedia'
    and c.active = 'TRUE'
group by 1,2,3,4,5,6,7
),

available_units as (
select
   oc.unit_id,
   oc.target_date
from {{ rmp_db }}.rm_platform.unit_occupancy_calendar oc
  join {{ prod_repl_db }}.flatbook.units u on oc.unit_id = u.id
    and u.corporate_sales_booking != TRUE
    and u.bookable_at <= oc.target_date
    and u.life_status in ('complete','onboarding')
where oc.data_freshness = (select max(data_freshness) from {{ rmp_db }}.rm_platform.unit_occupancy_calendar)
and oc.availability_t_0 = 1 and occupancy_t_0 = 0
),

latest_price as (
select
    d.unit_id,
    d.price_date,
    d.price
from {{ prod_repl_db }}.flatbook.date_pricing_changes d
    join available_units u on d.unit_id = u.unit_id and d.price_date = u.target_date
    join (select unit_id,price_date,max(created_at) as last_created from {{ prod_repl_db }}.flatbook.date_pricing_changes d where d.created_at > '2019-10-01' and d.price_date >= current_date group by 1,2) p on d.created_at = p.last_created
        and d.unit_id = p.unit_id and d.price_date = p.price_date),

collection_prices as (
select
    cu.collection_id,
    cu.collection_ref,
    cu.building_internal_ref,
    cu.city_id,
    l.price_date,
    mode(l.price) as mode,
    median(l.price) as median,
    max(l.price) as max
from collection_units cu
    join latest_price l on cu.unit_id = l.unit_id
group by 1,2,3,4,5
)

select
 current_date as snapshot_date,
 c.collection_id,
 c.collection_ref,
 c.building_internal_ref,
 c.city_id,
 c.price_date,
 (case when c.mode = c.median and c.mode != c.max then c.mode
       when c.mode != c.median and c.mode != c.max then c.median
       when c.mode != c.median and c.mode = c.max then c.mode else c.max end
  ) as price
 from collection_prices c

