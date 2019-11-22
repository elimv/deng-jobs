{{
    config(
        materialized='table'
    )
}}

with latest_comp_response as
(
    select
        co.handoff_prop_id as hotelid,
        co.comp_set_id, max(co.last_update_date) as last_updated
    from {{source('demand360', 'compset')}} co
    group by 1,2
)

  select
    co.handoff_prop_id as hotel_id,
    co.comp_set_id,
    co.provider_prop_id as mapped_building_id,
    b.internal_ref as mapped_internal_ref,
    (case when co.type = 'Sub' then 'Sonder' else 'Comp' end) as comp_type,
    co.name,
    co.address,
    c.name as city,
    c.id as city_id,
    co.state,
    co.country,
    co.postal_code,
    co.room_count,
    co.group_data_indicator,
    co.last_update_date as update_date
  from latest_comp_response l
    join {{source('demand360', 'compset')}} co on co.comp_set_id = l.comp_set_id
        and co.handoff_prop_id = l.hotelid
        and l.last_updated = co.last_update_date
    join {{source('flatbook_public', 'buildings')}} b on co.provider_prop_id = b.id
    join {{source('flatbook', 'cities')}} c on b.city_id = c.id
  order by 2,8