select
    city_id,
    city,
    nvl(segment_size_lower,0) as segment_size_lower,
    nvl(segment_size_upper,0) as segment_size_upper,
    nvl(or_lower,0) as or_lower,
    nvl(or_upper,0) as or_upper,
    nvl(price_factor,0) as price_factor
from {{ rmp_db }}.rm_platform.occupancy_multiplier
where city_id is not null
