    insert into {{ dwh_db }}.staging.active_units
    (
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
            sha1(concat(address_adj, concat(pub.city, concat(pub.br_count, pro.sleeps)))) as location_id
      from prod_repl.dashboards.units_derived pub
      join {{ prod_repl_db }}.flatbook.units pro using (id)
      where pub.life_status in ('complete','on_boarding')
            and pro.bookable_at is not null
            and pro.corporate_sales_booking = FALSE
    )