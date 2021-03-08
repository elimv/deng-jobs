select
    id,
    city_id,
    collection_id,
    formula_inputs,
    coalesce(los_multiplier::numeric,0.00) as los_multiplier,
    created_at,
    current_date as load_date
from public.fplos_logs
