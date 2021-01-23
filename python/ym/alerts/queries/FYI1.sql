SELECT distinct
  i.inquiry_id::text as inquiry_ID
  , unit_id::text as unit_id
  , u.internal_ref
  , u.bedroom_count as br_count
  , u.neighborhood
  , u.building_ref as building_ref_adj
  , u.city
  , DATEDIFF('day',i.inquiry_dt,i.check_in_dt) as DBA
  , check_in_dt
  , check_out_dt
  , i.total_local/DATEDIFF('day',i.check_in_dt,i.check_out_dt) as ADR

FROM {{ prod_repl_db }}.core_data_models.fact_inquiry i
LEFT JOIN {{ prod_repl_db }}.core_data_models.dim_unit u on u.id=i.unit_id
WHERE 1=1
    and datediff('hour', i.inquiry_dt, current_date()) <= 24
    and (datediff('day',i.inquiry_dt, i.check_in_dt) > 150)
    and i.state in ('booked')
    and u.city = '{{ city_name }}'