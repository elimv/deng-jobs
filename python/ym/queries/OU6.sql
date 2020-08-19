WITH sonder_units as (
  SELECT distinct
      id as unit_id,
      building_ref_adj,
      br_count
  FROM {{ prod_repl_db }}.dashboards.units_derived
  WHERE city = '{{ city_name }}'
    and br_count <= 1
)

, interested_hotels as (
   SELECT distinct
   hotel_id,
   building_ref_adj,
   br_count
   FROM {{ dwh_db }}.rategain.hotel_comps c
   JOIN sonder_units USING (unit_id)
   JOIN {{ dwh_db }}.rategain.hotellist h ON (hotel_id = hotelid)
   WHERE 1=1
    and (unit_id in (SELECT unit_id FROM sonder_units))
    and distance_meters <= {{ max_comps_dist }}*1610
    and starrating >= 3
    and starrating <= {{ max_starrating }}
    and c.hotel_id = h.hotelid
   )

, hotel_prices as (
    SELECT
       l.hotelid as hotel_id,
       building_ref_adj,
       br_count,
       checkindate as target_date,
       min(exclusiverate/datediff(day,checkindate,checkoutdate)) as min_price
    FROM {{ dwh_db }}.rategain.response_latest l
    JOIN interested_hotels i ON l.hotelid = i.hotel_id and checkindate >= current_date
    JOIN {{ dwh_db }}.rategain.comparable_hotel_roomtype r ON l.hotelid = r.hotel_id and l.mappedroomtype = r.comp_roomtype
    WHERE exclusiverate > 0
        and br_count <= 1
        and availability = 'AV'
    GROUP BY l.hotelid, building_ref_adj, checkindate, br_count
    ORDER BY checkindate, building_ref_adj, hotel_id
  )

, sonder_agg as (
SELECT
    target_date,
    building_ref_adj,
    u.building_id,
    neighborhood,
    u.neighborhood_id ,
    u.br_count,
    sum(availability_t_0*(1-occupancy_t_0)*price) as sum_price_available,
    sum(occupancy_t_0) as total_occupancy_t_0,
    sum(availability_t_0) as total_availability_t_0
FROM {{ rmp_db }}.rm_platform.unit_occupancy_calendar uoc
JOIN sonder_units su USING (unit_id)
JOIN {{ prod_repl_db }}.flatbook.units u ON (unit_id = u.id)
JOIN {{ prod_repl_db }}.flatbook.date_pricings dp ON uoc.unit_id = dp.unit_id and uoc.target_date = dp.price_dt
WHERE 1=1
  and datediff('day', bookable_at, target_date) >= 30
  and datediff('day', target_date, availability_end_dt) >= 0
  and data_freshness = ( SELECT max(data_freshness) as data_freshness FROM {{ rmp_db }}.rm_platform.unit_occupancy_calendar )
GROUP BY
    target_date,
    building_ref_adj,
    u.building_id,
    neighborhood,
    u.neighborhood_id,
    u.br_count
HAVING total_availability_t_0 >= 2
ORDER BY building_ref_adj, target_date
)

, sonder_metrics as (
  SELECT
    target_date,
    building_ref_adj,
    building_id,
    neighborhood,
    neighborhood_id,
    br_count,
    case when total_availability_t_0 > 0 then total_occupancy_t_0::real / total_availability_t_0 else 0 end as sonder_or,
    case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end as sonder_unbooked_adr,
    total_occupancy_t_0 as sonder_booked_count,
    total_availability_t_0-total_occupancy_t_0 as sonder_unbooked_count,
    total_availability_t_0 as sonder_unit_count
  FROM sonder_agg
  WHERE sonder_or < 1
  ORDER BY building_ref_adj, br_count, target_date
)

SELECT
    target_date,
    datediff('day', current_date, target_date) as dba,
    building_ref_adj,
    building_id,
    neighborhood,
    neighborhood_id,
    br_count,
    sonder_unbooked_adr,
    median(h.min_price) as avg_hotel_price,
    sonder_or,
    sonder_unbooked_adr / avg_hotel_price as price_ratio
FROM sonder_metrics s
JOIN hotel_prices h USING (target_date, building_ref_adj, br_count)
GROUP BY
    target_date,
    building_ref_adj,
    building_id,
    neighborhood,
    neighborhood_id,
    sonder_unbooked_adr,
    sonder_or,
    br_count
ORDER BY
    br_count,
    building_ref_adj,
    target_date