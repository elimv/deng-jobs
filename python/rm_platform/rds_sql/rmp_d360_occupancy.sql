with latest_comp_response as (
select
    co.handoff_prop_id as hotelid,
    co.comp_set_id, max(co.last_update_date) as last_updated
from demand360.compset co
group by 1,2
),

comp_set_total as (
select
  co.comp_set_id,
  cs.name as city,
  cs.id as city_id,
  sum(co.room_count) as rooms
from demand360.compset co
    join latest_comp_response lc on co.handoff_prop_id = lc.hotelid
        and co.last_update_date = lc.last_updated
    join flatbook.buildings b on co.provider_prop_id = b.id
    join flatbook.cities cs on b.city_id = cs.id
where co.type = 'Comp'
    and cs.load_date = (select max(load_date) from flatbook.cities)
    and b.load_date = (select max(load_date) from flatbook.buildings)
group by 1,2,3),

last_snapshot as (
select
    s.stay_date as target_date,
    s.comp_set_id,
    max(as_of_date) as last_snapshot,
    max(to_number(substring(file_ref_datetime_str from 1 for 8),'99999999')) as last_file_date
from demand360.standard s
group by 1,2
having max(as_of_date) > cast(current_date - interval '7 day' as date)
  ),


d360_occupancy as
(
select
    co.city,
    co.city_id,
    s.comp_set_id,
    s.stay_date as target_date,
    max(co.rooms) - sum(case when ms.market_segment_group = 'Group' or so.source_type in ('CRS','GDS') then (market_room_nights - hotel_room_nights) end) as total_rooms,
    sum(case when ms.market_segment_group != 'Group' and so.source_type in ('OTA','Direct','Brand.com') then (market_room_nights - hotel_room_nights) end) as units_occupied
from demand360.standard s
  join comp_set_total co on s.comp_set_id = co.comp_set_id
  join last_snapshot ls on s.as_of_date = ls.last_snapshot
       and s.stay_date = ls.target_date
       and ls.last_file_date = to_number(substring(s.file_ref_datetime_str from 1 for 8),'99999999')
       and ls.comp_set_id = s.comp_set_id
  join demand360.sources so on s.source_detail_code = so.source_code
  join demand360.market_segment ms on s.market_segment_detail_code = ms.segment_code
where s.stay_date >= current_date
group by 1,2,3,4
)

select
    city,
    city_id,
    comp_set_id,
    target_date,
    total_rooms,
    units_occupied,
    current_date as load_date
from d360_occupancy