select
    city,
    city_id,
    target_date,
    snapshot_date,
    booking_pct,
    property_size
from {{ rmp_db }}.rm_platform.covid_booking_progress


