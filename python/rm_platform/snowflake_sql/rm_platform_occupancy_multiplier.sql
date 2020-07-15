select
    city_id,
    city,
    nvl(or_lower,0) as or_lower,
    nvl(or_upper,0) as or_upper,
    nvl(price_factor,0) as price_factor
from {{ rmp_db }}.rm_platform.occupancy_multiplier
