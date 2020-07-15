select
    city,
    city_id,
    target_date,
    snapshot_date,
    booking_pct,
    property_size
from {{ rmp_db }}.rm_platform.market_booking_progress
where snapshot_date between to_date('2019-01-01') and to_date('2020-12-31')

