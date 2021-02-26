with building_name AS (
  SELECT
  u.building_id
    , booking_com_ad_name as ad_name
    FROM core_data_models.dim_unit u
      left join flatbook.units u2 on u2.id = u.id
      WHERE (booking_com_ad_name is not null and booking_com_ad_name <> '')
      AND u.bookable_at <= current_date
      and approx_dead_date > current_date
)

SELECT distinct
    u.building_id
  , u.building_ref
  , bn.ad_name
  , u.STREET_ADDRESS||', '||u.city||', '||country_name||', '||u.postal_code as bldg_address
  , count(case when u.bookable_at <= current_date and approx_dead_date > current_date then 1 end) as live_units
  , 'live' as BUILDING_LIFE_STATUS
  , u.city as city
  , m.region as region
  , m.territory as territory
  , m.general_manager as general_manager
  , case when u.hotel_product then 'hotel' else 'mf' end as product_type
  , date_trunc('quarter',min(u.bookable_at))::date as launch_quarter
  , null as trip_advisor_link
FROM core_data_models.dim_unit u
  left join flatbook.units u2 on u2.id = u.id
  left join building_name bn on bn.building_id = u.building_id
  left join dwh.gsheet.city_region_gm_mapping m on m.city_id = u.city_id
  left join flatbook.buildings b on b.id = u.building_id
WHERE true
    AND approx_dead_date > current_date
    and u.bookable_at <= current_date
GROUP BY
  u.building_ref,
  u.building_id,
  bn.ad_name,
  bldg_address,
  region,
  u.city,
  territory,
  general_manager,
  product_type,
  b.street_address
ORDER BY 1 asc

