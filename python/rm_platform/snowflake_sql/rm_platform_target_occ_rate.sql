select
    city,
    city_id,
    property_size,
    target_date,
    occ_rate
from {{ rmp_db }}.rm_platform.target_occ_rate

