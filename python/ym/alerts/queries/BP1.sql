SELECT
    u.building_ref as building_ref_adj
  , inquiry_id
  , to_varchar(i.check_in_dt,'yyyy-mm-dd') as target_date
  , datediff('day', current_date, i.check_in_dt) as dba
  , u.internal_ref
  , u.id as unit_id
  , u.bedroom_count as br_count
  , u.neighborhood
  , u.city
FROM {{ prod_repl_db }}.core_data_models.fact_inquiry i
LEFT JOIN {{ prod_repl_db }}.core_data_models.dim_unit u ON u.id = i.unit_id
WHERE datediff('month', current_date, i.check_in_dt) >= 4
    and datediff('day', i.booked_at, current_date) <= 2
    and corporate_sales_booking != TRUE
    and u.city = '{{ city_name }}'
    and building_ref_adj in
    (
      SELECT building_ref as building_ref_adj
      FROM {{ prod_repl_db }}.core_data_models.fact_inquiry i
      LEFT JOIN {{ prod_repl_db }}.core_data_models.dim_unit u ON u.id = i.unit_id
      WHERE datediff('month',current_date,i.check_in_dt) >= 4
          and datediff('day',i.booked_at, current_date) <= 2
          and corporate_sales_booking != TRUE
          and u.city = '{{ city_name }}'
      GROUP BY building_ref_adj
      HAVING count(i.inquiry_id) >= 3
     )
ORDER BY building_ref_adj, target_date