select
    city,
    building_id,
    building_ref,
    br_count,
    nvl(rent,0) as rent,
    nvl(ltr_price,0) as ltr_price,
    nvl(ltr_floor,0) as ltr_floor,
    nvl(ym_upper_limit,0) as ym_upper_limit,
    nvl(ym_lower_limit,0) as ym_lower_limit,
    nvl(dba_lower_limit,0) as dba_lower_limit,
    nvl(dba_upper_limit,0) as dba_upper_limit
from {{ rmp_db }}.rm_platform.ltr_pricing_limits
