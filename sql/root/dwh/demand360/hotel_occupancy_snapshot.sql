{{
    config(
        materialized='table'
    )
}}

with latest_comp_response as (
  select
    co.handoff_prop_id as hotelid,
    co.comp_set_id,
    max(co.last_update_date) as last_updated
  from {{source('demand360', 'compset')}} co
  group by 1,2
),

properties as (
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
    co.last_update_date as updated_at
  from latest_comp_response l
  join {{source('demand360', 'compset')}} co on co.comp_set_id = l.comp_set_id
        and co.handoff_prop_id = l.hotelid
        and l.last_updated = co.last_update_date
  join {{source('flatbook_public', 'buildings')}} b on co.provider_prop_id = b.id
  join {{source('flatbook', 'cities')}} c on b.city_id = c.id
  ),

comp_set_total as (
  select
      p.comp_set_id,
      p.mapped_building_id,
      p.city,
      p.city_id,
      p.mapped_internal_ref,
      sum(room_count) as room_count
  from properties p
  where comp_type = 'Comp'
  group by 1,2,3,4,5),

last_snapshot as (
  select
    s.as_of_date as snapshot_date,
    s.stay_date as target_date,
    s.comp_set_id,
    max(to_number(split_part(file_ref_datetime_str,'_',1))) as last_snapshot
  from {{source('demand360', 'standard')}} s
  group by 1,2,3),

last_snapshot_h as (
  select
    s.as_of_date as snapshot_date,
    s.stay_date as target_date,
    s.comp_set_id,
    max(to_number(split_part(file_ref_datetime_str,'_',1))) as last_snapshot
  from {{source('demand360', 'standard_h')}} s
  group by 1,2,3),

standard_file as (
  select
    s.as_of_date as snapshot_date,
    s.stay_date as target_date,
    'S' as source_file,
    co.city,
    co.city_id,
    s.comp_set_id,
    co.mapped_building_id,
    co.mapped_internal_ref,
    to_number(split_part(s.file_ref_datetime_str,'_',1)) as file_date_str,
    sum(s.market_room_nights - s.hotel_room_nights) as booked_rooms,
    co.room_count as total_rooms,
    sum(s.market_revenue - s.hotel_revenue) as revenue,
    s.currency_code,
    sum(s.market_lead_time_same_day - s.hotel_lead_time_same_day) as t0_pickup,
    sum(s.market_lead_time_1_3_days - s.hotel_lead_time_1_3_days) as t3_pickup,
    sum(s.market_lead_time_4_7_days - s.hotel_lead_time_4_7_days) as t7_pickup,
    sum(s.market_lead_time_8_14_days - s.hotel_lead_time_8_14_days) as t14_pickup,
    sum(s.market_lead_time_15_30_days - s.hotel_lead_time_15_30_days) as t30_pickup,
    sum(s.market_lead_time_31_days - s.hotel_lead_time_31_days) as t100_pickup
  from {{source('demand360', 'standard')}} s
    join comp_set_total co on s.comp_set_id = co.comp_set_id
    join last_snapshot ls on s.as_of_date = ls.snapshot_date and s.stay_date = ls.target_date and ls.last_snapshot = to_number(split_part(s.file_ref_datetime_str,'_',1)) and ls.comp_set_id = s.comp_set_id
group by 1,2,3,4,5,6,7,8,9,11,13
),

historical_file as (
  select
    s.as_of_date as snapshot_date,
    s.stay_date as target_date,
    'H' as source_file,
    co.city,
    co.city_id,
    s.comp_set_id,
    co.mapped_building_id,
    co.mapped_internal_ref,
    to_number(split_part(s.file_ref_datetime_str,'_',1)) as file_date_str,
    sum(s.market_room_nights - s.hotel_room_nights) as booked_rooms,
    co.room_count as total_rooms,
    sum(s.market_revenue - s.hotel_revenue) as revenue,
    s.currency_code,
    sum(s.market_lead_time_same_day - s.hotel_lead_time_same_day) as t0_pickup,
    sum(s.market_lead_time_1_3_days - s.hotel_lead_time_1_3_days) as t3_pickup,
    sum(s.market_lead_time_4_7_days - s.hotel_lead_time_4_7_days) as t7_pickup,
    sum(s.market_lead_time_8_14_days - s.hotel_lead_time_8_14_days) as t14_pickup,
    sum(s.market_lead_time_15_30_days - s.hotel_lead_time_15_30_days) as t30_pickup,
    sum(s.market_lead_time_31_days - s.hotel_lead_time_31_days) as t100_pickup
  from {{source('demand360', 'standard_h')}} s
    join comp_set_total co on s.comp_set_id = co.comp_set_id
    join last_snapshot_h ls on s.as_of_date = ls.snapshot_date and s.stay_date = ls.target_date and ls.last_snapshot = to_number(split_part(s.file_ref_datetime_str,'_',1)) and ls.comp_set_id = s.comp_set_id
group by 1,2,3,4,5,6,7,8,9,11,13
),

full_history as (
  select s.*,
    g.market_unsold_block - g.hotel_unsold_block as group_blocks_unsold,
    g.market_group_room_nights - g.hotel_group_room_nights as group_rooms_sold
  from standard_file s
  join {{source('demand360', 'file_group')}} g on s.comp_set_id = g.comp_set_id
        and s.snapshot_date = g.as_of_date
        and s.file_date_str = to_number(split_part(g.file_ref_datetime_str,'_',1))
        and s.target_date = g.stay_date
  union all
  select s.*,
    g.market_unsold_block - g.hotel_unsold_block as group_blocks_unsold,
    g.market_group_room_nights - g.hotel_group_room_nights as group_rooms_sold
  from historical_file s
  join {{source('demand360', 'file_group_h')}} g on s.comp_set_id = g.comp_set_id
        and s.snapshot_date = g.as_of_date
        and s.file_date_str = to_number(split_part(g.file_ref_datetime_str,'_',1))
        and s.target_date = g.stay_date)

select *
from full_history
order by 3,2,1 asc