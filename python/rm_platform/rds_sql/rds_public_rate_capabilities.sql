select
    id,
    rate_id,
    capability_type,
    capability_metadata,
    price_formula,
    current_date as load_date
from public.rate_capabilities
