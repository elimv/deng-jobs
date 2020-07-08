select
  unit_id,
  target_date,
  price,
  from_price,
  city_id,
  building_id,
  br_count,
  load_date
from rm_platform.price_reduction_1
where load_date = (select max(load_date) from rm_platform.price_reduction_1)

