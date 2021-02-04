WITH price_schedule as (
SELECT
    p.snapshot_date,
    p.target_date,
    p.unit_id,
    p.price_multiplier
FROM rm_platform.price_elasticity_experiment_input p
WHERE (p.snapshot_date = (current_date)::date and p.price_multiplier != 1) -- prices scheduled to reset today
    or (p.snapshot_date = ((current_date)::date - 1)::date and p.price_multiplier != 1) -- prices from yesterday to reset
),

flatbook_units as
(
SELECT
    max(load_date) as max_load_date
FROM flatbook.units
),

flatbook_buildings as
(
SELECT
    max(load_date) as max_load_date
FROM flatbook.buildings
),

flatbook_cities as
(
SELECT
    max(load_date) as max_load_date
FROM flatbook.cities
),

flatbook_date_pricings as
(
SELECT
    max(load_date) as max_load_date
FROM flatbook.date_pricings
),

current_prices as (
SELECT
  dp.unit_id,
  u.building_id,
  b.internal_ref as building_ref,
  u.city_id,
  c.name as city,
  u.br_count,
  dp.price_dt as target_date,
  dp.price
FROM flatbook.date_pricings dp
JOIN flatbook.units u ON dp.unit_id = u.id
JOIN flatbook.buildings b ON u.building_id = b.id
JOIN flatbook.cities c ON b.city_id = c.id
WHERE 1=1
    and u.life_status in ('complete','on_boarding')
    and u.bookable_at is not null
    and u.corporate_sales_booking = false
    and dp.load_date = (SELECT max_load_date FROM flatbook_date_pricings)
    and u.load_date = (SELECT max_load_date FROM flatbook_units)
    and b.load_date = (SELECT max_load_date FROM flatbook_buildings)
    and c.load_date = (SELECT max_load_date FROM flatbook_cities)
),

final_prices as
(
SELECT
  c.city_id,
  c.city,
  c.building_id,
  c.building_ref,
  c.unit_id,
  c.br_count as bedroom_count,
  c.target_date,
  (case when p.snapshot_date = ((current_date)::date)::date and c.price * coalesce(p.price_multiplier,1) > a.price_min then c.price * coalesce(p.price_multiplier,1)
        when p.snapshot_date = ((current_date)::date)::date and c.price * coalesce(p.price_multiplier,1) <= a.price_min then a.price_min -- current-day price changes
        when p.snapshot_date = ((current_date)::date -1)::date and p.price_multiplier = 0.9  and l.price_multiplier <= 0.9 then c.price * 1.111 -- price resets from yesterday
        when p.snapshot_date = ((current_date)::date -1)::date and p.price_multiplier = 0.9  and l.price_multiplier > 0.9 then c.price * (1/l.price_multiplier) -- price resets from yesterday
        when p.snapshot_date = ((current_date)::date -1)::date and p.price_multiplier = 1.1 then c.price * 0.909
        when p.snapshot_date = ((current_date)::date -1)::date and p.price_multiplier = 0.9 and l.price_multiplier is null then c.price * 1.111 end) as price,
  c.price as from_price,
  (current_date)::date as snapshot_date,
  current_date as load_date
FROM current_prices c
JOIN price_schedule p ON c.unit_id = p.unit_id and c.target_date = p.target_date
JOIN rm_platform.comp_price_ratio_automation a ON c.building_ref = a.building_internal_ref and c.br_count = a.br_count
LEFT JOIN rm_platform.yesterday_elasticity_changes l ON p.unit_id = l.unit_id
    and p.snapshot_date = l.created_date
    and p.target_date = l.target_date

)

SELECT
  city_id,
  city,
  building_id,
  building_ref,
  unit_id,
  bedroom_count,
  target_date,
  price,
  from_price,
  snapshot_date,
  load_date
FROM final_prices
WHERE price is not null and from_price is not null
    and city_id <> 17 -- 04-Feb-2021 remove PHI https://app.asana.com/0/0/1199897656271055/f
