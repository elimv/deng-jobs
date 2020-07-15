select
    city,
    building_internal_ref,
    br_count,
    dba_lower_bound,
    dba_upper_bound,
    airbnb_min_ratio,
    airbnb_max_ratio,
    hotel_min_ratio,
    hotel_max_ratio,
    comp_key,
    price_min
from {{ rmp_db }}.rm_platform.comp_price_ratio_automation
