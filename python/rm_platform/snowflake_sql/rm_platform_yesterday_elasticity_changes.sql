SELECT
  u.id as unit_id,
  date_trunc('day',d.created_at)::date as created_date,
  d.price_date as target_date,
  nvl(round(d.price/d.from_price,2),0) as price_multiplier
FROM {{ prod_repl_db }}.flatbook_public.date_pricing_changes d
JOIN {{ prod_repl_db }}.flatbook.units u ON d.unit_id = u.id
JOIN {{ prod_repl_db }}.flatbook.buildings b ON u.building_id = b.id
JOIN {{ prod_repl_db }}.flatbook.cities c ON b.city_id = c.id
JOIN {{ prod_repl_db }}.flatbook.rmp_pricing_adjustment_logs r ON r.date_pricing_id = d.date_pricing_id
      and r.outcome = 'applied'  and r.rule = 'price_elasticity'
      and r.from_price != r.price and r.created_at >= d.created_at
      and datediff('minute',d.created_at, r.created_at) >= 0
      and datediff('minute',d.created_at,r.created_at) <5
WHERE date_trunc('day',d.created_at) = current_date - 1
