select
    id,
    collection_id,
    channel,
    rate_id,
    is_active,
    current_date as load_date
from public.collection_channel_rates
