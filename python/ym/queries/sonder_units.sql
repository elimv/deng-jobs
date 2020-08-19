--Gets the valid units for the city
select
  ID as unit_id
from {{ prod_repl_db }}.core_data_models.dim_unit u
where 1=1
  and corporate_sales_booking = false
  and life_status ilike 'complete'
  --and availability_start_dt <= current_date
  and datediff('day', bookable_at, current_date) >= 30
  and city ilike '{{ city_name }}'