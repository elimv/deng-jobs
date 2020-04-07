select
    id,
    name,
    description,
    booking_qualifiers,
    is_locked,
    current_date as load_date
from public.rates
