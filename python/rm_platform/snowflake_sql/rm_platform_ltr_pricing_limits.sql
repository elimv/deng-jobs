select
    city,
    building_id,
    building_ref,
    br_count,
    nvl(rent,0) as rent,
    nvl(ltr_price,0) as ltr_price,
    ltr_floor,
    ym_upper_limit,
    ym_lower_limit,
    dba_lower_limit,
    dba_upper_limit
from rm_platform.rm_platform.ltr_pricing_limits
