select
    nvl(unbooked_room_min,0) as unbooked_room_min,
    nvl(unbooked_room_max,0) as unbooked_room_max,
    nvl(dba_lower,0) as dba_lower,
    nvl(dba_upper,0) as dba_upper,
    nvl(bookable_delta_lower,0) as bookable_delta_lower,
    nvl(bookable_delta_upper,0) as bookable_delta_upper,
    nvl(price_change_lower,0.00) as price_change_lower,
    nvl(price_change_upper,0.00) as price_change_upper
from {{ rmp_db }}.rm_platform.availability_change_automation
