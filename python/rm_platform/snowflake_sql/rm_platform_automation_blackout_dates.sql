select
 city,
 building_internal_ref,
 br_count,
 blackout_date
from {{ rmp_db }}.rm_platform.automation_blackout_dates
