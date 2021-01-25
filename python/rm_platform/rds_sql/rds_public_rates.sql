select
    id,
    name,
    description,
    booking_qualifiers,
    is_locked,
    rate_type,
    current_date as load_date
from public.rates
