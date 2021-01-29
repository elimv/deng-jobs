--Here, use target_occ_rate as a final and market_booking_progress as a multiplier to generate the booking curve

select
    city,
    city_id,
    CASE WHEN property_size = '0' THEN 0
    WHEN property_size = '1' THEN 1
    WHEN property_size = '2' THEN 2
    WHEN property_size = '3' THEN 3
    WHEN property_size = '4+' THEN 4
    ELSE NULL END as br_count,
    target_date,
    (occ_rate * booking_pct) as bc_target
from {{ rmp_db }}.rm_platform.target_occ_rate t
join {{ rmp_db }}.rm_platform.market_booking_progress p using (city, city_id, property_size, target_date)
where 1=1
    and snapshot_date = current_date
    and target_date < dateadd('day', 399, current_date)
    and target_date > dateadd('day', {{ dba_cutoff }}, current_date)
    and br_count in (0, 1, 2, 3, 4)
    and p.city = '{{ city_name }}'

order by target_date, city, br_count