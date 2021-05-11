WITH listing_ad_name AS (
  WITH title_listing AS (
    SELECT regexp_replace(NAME, '\\D') AS listing_id, 
      content AS title_name, 
      NAME 
    FROM otautomate_public.templates
    WHERE NAME like '%title%'
  ) 

  SELECT 
    DISTINCT listables.building_id,
    max(CASE WHEN TYPE ilike '%booking%' THEN tl.title_name END) AS building_ad_name 
  FROM 
    otautomate_public.listings 
    LEFT JOIN otautomate_public.collections_listings cl ON cl.listing_id = listings.id 
    LEFT JOIN otautomate_public.collections ON collections.id = cl.collection_id 
    LEFT JOIN otautomate_public.representations r ON r.collection_id = collections.id 
    LEFT JOIN otautomate_public.listables ON listables.id = r.listable_id 
    LEFT JOIN title_listing tl ON tl.listing_id = listings.id 
  WHERE 
    listings.active = 'TRUE' 
    AND collections.active = 'TRUE' 
    AND listables.active = 'TRUE'
    AND listings._FIVETRAN_DELETED is null 
    AND cl._FIVETRAN_DELETED is null 
    AND collections._FIVETRAN_DELETED is null 
    AND listables._FIVETRAN_DELETED is null 
  GROUP BY 1
)

, flatbook_ad_name as 

(
select  building_id , max(BOOKING_COM_AD_NAME) as building_ad_name from flatbook.units
group by 1 
)

  SELECT 
    DISTINCT u.building_id, 
    u.building_ref, 
    coalesce(ba.building_ad_name, fa.building_ad_name) as ad_name, 
    concat(u.STREET_ADDRESS, ', ', u.city, ', ', u.country_name, ', ', u.postal_code) AS bldg_address, 
    coalesce(sum(case when approx_dead_date > CURRENT_DATE AND u.bookable_at <= CURRENT_DATE then 1 end ),0) AS live_units, 
    max(case when u.life_status not ilike '%dead%' then 'live' else 'dead' end) AS BUILDING_LIFE_STATUS, 
    u.city AS city, 
    m.region AS region, 
    m.territory AS territory, 
    m.general_manager AS general_manager, 
    CASE WHEN u.hotel_product THEN 'hotel' ELSE 'mf' END AS product_type, 
    date_trunc('quarter', min(u.bookable_at))::date AS launch_quarter, 
    REVIEWS_URL AS trip_advisor_link 
  FROM 
    core_data_models.dim_unit u 
    LEFT JOIN dwh.gsheet.city_region_gm_mapping m ON m.city_id = u.city_id 
    LEFT JOIN dwh.gsheet.TRIPADVISOR_LISTING tal ON tal.building_id = u.building_id 
    LEFT JOIN listing_ad_name ba ON ba.building_id = u.building_id 
    left join flatbook_ad_name fa on fa.building_id = u.building_id 
  WHERE 
  u.building_ref is not null
  and
  u.bookable_at is not null 
  GROUP BY 
    u.building_ref, 
    u.building_id, 
    ba.building_ad_name, 
    fa.building_ad_name,
    bldg_address, 
    region, 
    u.city, 
    territory, 
    general_manager, 
    product_type, 
    trip_advisor_link
  ORDER BY 1 ASC