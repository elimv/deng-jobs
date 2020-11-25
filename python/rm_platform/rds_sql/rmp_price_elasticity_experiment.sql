with dates as
(
SELECT
    distinct snapshot_date as snapshots
FROM rm_platform.price_elasticity_experiment_input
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

target_date_unit_prices as (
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
  --and u.id = 5836 and dp.price_dt = '2021-03-26'
),

target_price_snapshots as
(
SELECT
    a.*
   ,d.snapshots as snapshot_date
FROM target_date_unit_prices a
CROSS JOIN dates d
)

SELECT
    a.city_id,
    a.city,
    a.building_id,
    a.building_ref,
    a.unit_id,
    a.br_count as bedroom_count,
    a.target_date,
    a.price * coalesce(e.price_multiplier,1) as price,
    a.price as from_price,
    a.snapshot_date,
    current_date as load_date
FROM all_units a
LEFT JOIN rm_platform.price_elasticity_experiment_input e
     ON a.unit_id = e.unit_id
    and a.target_date = e.target_date
    and a.snapshot_date = e.snapshot_date
--where a.unit_id = 5836 and a.target_date = '2021-03-26' and a.snapshot_date = '2021-01-07'