select
  id,
  type,
  format,
  value,
  first_checkin_date,
  last_checkin_date,
  current_date as load_date
from public.price_adjustments
