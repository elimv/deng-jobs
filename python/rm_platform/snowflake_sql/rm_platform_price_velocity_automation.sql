select
    city_id,
    city,
    nvl(segment_size_lower,0) as segment_size_lower,
    nvl(segment_size_upper,0) as segment_size_upper,
    nvl(dba_lower,0) as dba_lower,
    nvl(dba_upper,0) as dba_upper,
    nvl(pickup_lower,0) as pickup_lower,
    nvl(pickup_upper,0) as pickup_upper,
    nvl(price_change_lower,0) as price_change_lower,
    nvl(price_change_upper,0) as price_change_upper
from {{ rmp_db }}.rm_platform.price_velocity_automation
