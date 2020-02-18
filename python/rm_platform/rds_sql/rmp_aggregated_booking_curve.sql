select
    neighborhood,
    neighborhood_id,
    city,
    city_id,
    br_count,
    dba,
    sum(booking_counter) as booking_count,
    count(*) as unit_count,
    string_agg(cast(unit_id as text),';') as unit_list
from rm_platform.booking_curve_per_unit
group by
    city,
    city_id,
    neighborhood,
    neighborhood_id,
    br_count,
    dba