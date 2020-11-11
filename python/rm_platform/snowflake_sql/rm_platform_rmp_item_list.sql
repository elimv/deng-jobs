select
    item_id,
    item_grain,
    nvl(start_date, current_date) as start_date,
    nvl(end_date, current_date) as end_date,
    nvl(notes,'NULL') as notes,
    nvl(updated_at, current_timestamp)::timestamp_ntz as updated_at
from {{ rmp_db }}.rm_platform.rmp_item_list
