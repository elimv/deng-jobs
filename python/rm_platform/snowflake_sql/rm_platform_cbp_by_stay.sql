select
    city,
    property_size,
    stay_type,
    city_id,
    target_date,
    snapshot_date,
    booking_pct
from {{ rmp_db }}.rm_platform.covid_booking_progress_by_stay