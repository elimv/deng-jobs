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
    listings.active = TRUE
    AND collections.active = TRUE
    AND listables.active = TRUE
    AND COALESCE(listings._fivetran_deleted,FALSE) = FALSE
    AND COALESCE(cl._fivetran_deleted,FALSE) = FALSE
    AND COALESCE(collections._fivetran_deleted,FALSE) = FALSE
    AND COALESCE(listables._fivetran_deleted,FALSE) = FALSE
  GROUP BY 1
)

, flatbook_ad_name as 

(
select  building_id , max(BOOKING_COM_AD_NAME) as building_ad_name from flatbook.units
group by 1 
)

, building_display_name as 
(
select id as building_id, display_name as building_display_name  from flatbook.buildings
)

  SELECT 
    u.building_id, 
    u.building_ref, 
    coalesce(ba.building_ad_name, fa.building_ad_name, building_display_name.building_display_name) as ad_name, 
    concat(u.STREET_ADDRESS, ', ', u.city, ', ', u.country_name, ', ', u.postal_code) AS bldg_address, 
    count(DISTINCT u.internal_ref) AS live_units, 
    'live' AS BUILDING_LIFE_STATUS,
    u.city AS city, 
    m.region AS region, 
    m.territory AS territory, 
    m.general_manager AS general_manager, 
    CASE WHEN u.property_type = 'hotel' THEN 'hotel' ELSE 'mf' END AS product_type, 
    date_trunc('quarter', min(u.bookable_at))::date AS launch_quarter, 
    REVIEWS_URL AS trip_advisor_link,
    m.VOICES_FULL_NAME_1,
    m.VOICES_EMAIL_1,
    m.VOICES_TITLE_1,
    m.VOICES_FULL_NAME_2,
    m.VOICES_EMAIL_2,
    m.VOICES_TITLE_2,
    m.VOICES_FULL_NAME_3,
    m.VOICES_EMAIL_3,
    m.VOICES_TITLE_3
  FROM 
    core_data_models.dim_unit u 
    LEFT JOIN dwh.gsheet.city_region_gm_mapping m ON m.city_id = u.city_id 
    LEFT JOIN dwh.gsheet.TRIPADVISOR_LISTING tal ON tal.building_id = u.building_id 
    LEFT JOIN listing_ad_name ba ON ba.building_id = u.building_id 
    LEFT JOIN flatbook_ad_name fa on fa.building_id = u.building_id
    LEFT JOIN building_display_name on building_display_name.building_id = u.building_id 
  WHERE 
  approx_dead_date > CURRENT_DATE 
  AND u.bookable_at <= CURRENT_DATE
  GROUP BY 
    u.building_ref, 
    u.building_id, 
    ba.building_ad_name, 
    fa.building_ad_name,
    building_display_name.building_display_name,
    bldg_address, 
    region, 
    u.city, 
    territory, 
    general_manager, 
    product_type, 
    trip_advisor_link,
    m.VOICES_FULL_NAME_1,
    m.VOICES_EMAIL_1,
    m.VOICES_TITLE_1,
    m.VOICES_FULL_NAME_2,
    m.VOICES_EMAIL_2,
    m.VOICES_TITLE_2,
    m.VOICES_FULL_NAME_3,
    m.VOICES_EMAIL_3,
    m.VOICES_TITLE_3
  ORDER BY 1 ASC