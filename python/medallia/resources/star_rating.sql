WITH countries AS (
  SELECT DISTINCT accounts_phone_numbers.account_id
    , last_value(
      countries.name
    ) IGNORE NULLS OVER (
      PARTITION BY accounts_phone_numbers.account_id ORDER BY accounts_phone_numbers.created_at
    ) AS country
  FROM flatbook.accounts_phone_numbers
  LEFT JOIN netsuite.countries ON countries.short_name = accounts_phone_numbers.country_name
)

, ts_check AS (
  SELECT
    id
    , inquiry_id
    , result AS ts_check_result
  FROM flatbook.tas_risk_reports
  WHERE COALESCE(_fivetran_deleted,FALSE) = FALSE
  QUALIFY row_number() OVER (PARTITION BY inquiry_id ORDER BY updated_at::DATE DESC) = 1
)

, listing_ad_name AS (
  WITH title_listing AS (
    SELECT regexp_replace(name, '\\D') AS listing_id
      , content AS title_name
      , name
    FROM otautomate_public.templates
    WHERE name LIKE '%title%'
  )

  SELECT
    listables.building_id
    , max(CASE WHEN listings.type ILIKE '%booking%' THEN title_listing.title_name END) AS building_ad_name
  FROM
    otautomate_public.listings
  LEFT JOIN otautomate_public.collections_listings ON collections_listings.listing_id = listings.id
  LEFT JOIN otautomate_public.collections ON collections.id = collections_listings.collection_id
  LEFT JOIN otautomate_public.representations ON representations.collection_id = collections.id
  LEFT JOIN otautomate_public.listables ON listables.id = representations.listable_id
  LEFT JOIN title_listing ON title_listing.listing_id = listings.id
  WHERE
    listings.active = TRUE
    AND collections.active = TRUE
    AND listables.active = TRUE
    AND coalesce(listings._fivetran_deleted, FALSE) = FALSE
    AND coalesce(collections_listings._fivetran_deleted, FALSE) = FALSE
    AND coalesce(collections._fivetran_deleted, FALSE) = FALSE
    AND coalesce(listables._fivetran_deleted, FALSE) = FALSE
  GROUP BY listables.building_id
)

, flatbook_ad_name AS (
  SELECT
    building_id
    , max(booking_com_ad_name) AS building_ad_name
  FROM flatbook.units
  GROUP BY building_id
)

, building_display_name as 
(
select id as building_id, display_name as building_display_name  from flatbook.buildings
)

SELECT
  reviews.inquiry_id
  , accounts.first_name
  , accounts.last_name
  , inquiry.check_in_dt
  , inquiry.check_out_dt
  , reviews.building_id
  , coalesce(listing_ad_name.building_ad_name, flatbook_ad_name.building_ad_name, building_display_name.building_display_name) AS ad_name
  , inquiry_source.confirmation_code
  , inquiry.unit_id
  , unit.internal_ref
  , accounts.phone
  , inquiry.state_derived AS reservation_status
  , inquiry.rental_site_name AS channel
  , countries.country AS country_of_origin
  , datediff('year', accounts.date_of_birth, inquiry.booked_at) AS age
  , CASE WHEN accounts.marketing_opt_in THEN TRUE ELSE FALSE END AS marketing_opt_in
  , inquiry.inquiry_type
  , reviews.creation_date
  , reviews.feedback_date
  , reviews.survey_method
  , reviews.review_channel
  , CASE WHEN reviews.source = 'airbnb'
    THEN reviews.overall_score/2 
    ELSE reviews.overall_score
    END AS overall_score
  , reviews.source
  , reviews.trust_and_safety_state
  , ts_check.ts_check_result
  , concat('https://admin.sonder.com/inquiries/',reviews.inquiry_id) as inquiry_link
FROM core_data_models.guest_experience.fact_review AS reviews
INNER JOIN core_data_models.fact_inquiry AS inquiry ON reviews.inquiry_id = inquiry.inquiry_id
INNER JOIN flatbook.accounts ON accounts.id = inquiry.guest_account_id
INNER JOIN core_data_models.dim_unit AS unit ON  unit.id = inquiry.unit_id
INNER JOIN flatbook.inquiries AS inquiry_source ON inquiry_source.id = inquiry.inquiry_id AND inquiry.table_source = 'inquiries'
LEFT JOIN ts_check ON ts_check.inquiry_id = inquiry.inquiry_id
LEFT JOIN listing_ad_name ON listing_ad_name.building_id =  unit.building_id
LEFT JOIN flatbook_ad_name ON flatbook_ad_name.building_id =  unit.building_id
LEFT JOIN countries ON countries.account_id = accounts.id
LEFT JOIN building_display_name on building_display_name.building_id = unit.building_id 
WHERE (reviews.is_csat_survey OR reviews.is_airbnb_as_csat)
  AND inquiry.check_out_dt > '6/30/2021'
  AND reviews.feedback_date = dateadd('day', -1, current_date)
  AND inquiry.table_source IN ('inquiries')
  AND inquiry.inquiry_type IN ('GuestInquiry')
  AND (accounts.trust_and_safety_state IN ('trusted', 'approved')
    OR accounts.trust_and_safety_state IS NULL)
  AND inquiry.guest_account_id IS NOT NULL
  AND (NOT ENDSWITH(accounts.email, '@sonder.com') OR CONTAINS(accounts.email, 'airbnb'))
  AND inquiry.state_derived = 'booked'