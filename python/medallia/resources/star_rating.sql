WITH countries AS (
  SELECT DISTINCT accounts_phone_numbers.account_id
    , last_value(
      c.name
    ) IGNORE NULLS OVER (
      PARTITION BY accounts_phone_numbers.account_id ORDER BY accounts_phone_numbers.created_at
    ) AS country
  FROM flatbook.accounts_phone_numbers
  LEFT JOIN netsuite.countries AS c ON c.short_name = accounts_phone_numbers.country_name
)

, ts_check AS (
  SELECT
    id
    , inquiry_id
    , result AS ts_check_result
  FROM flatbook.tas_risk_reports
  WHERE _fivetran_deleted = FALSE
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
    , max(CASE WHEN listings.type ILIKE '%booking%' THEN tl.title_name END) AS building_ad_name
  FROM
    otautomate_public.listings
  LEFT JOIN otautomate_public.collections_listings AS cl ON cl.listing_id = listings.id
  LEFT JOIN otautomate_public.collections ON collections.id = cl.collection_id
  LEFT JOIN otautomate_public.representations AS r ON r.collection_id = collections.id
  LEFT JOIN otautomate_public.listables ON listables.id = r.listable_id
  LEFT JOIN title_listing AS tl ON tl.listing_id = listings.id
  WHERE
    listings.active = TRUE
    AND collections.active = TRUE
    AND listables.active = TRUE
    AND coalesce(listings._fivetran_deleted, FALSE) = FALSE
    AND coalesce(cl._fivetran_deleted, FALSE) = FALSE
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

SELECT
  r.inquiry_id
  , a.first_name
  , a.last_name
  , i.check_in_dt
  , i.check_out_dt
  , r.building_id
  , coalesce(ba.building_ad_name, fa.building_ad_name) AS ad_name
  , inq.confirmation_code
  , i.unit_id
  , u.internal_ref
  , a.phone
  , i.state_derived AS reservation_status
  , i.rental_site_name AS channel
  , c.country AS country_of_origin
  , datediff('year', accounts.date_of_birth, i.booked_at) AS age
  , CASE WHEN a.marketing_opt_in THEN TRUE ELSE FALSE END AS marketing_opt_in
  , i.inquiry_type
  , r.creation_date
  , r.feedback_date
  , r.survey_method
  , r.review_channel
  , r.overall_score
  , r.source
  , r.trust_and_safety_state
  , ts.ts_check_result
FROM core_data_models.guest_experience.fact_review AS r
INNER JOIN core_data_models.fact_inquiry AS i ON r.inquiry_id = i.inquiry_id
INNER JOIN flatbook.accounts AS a ON a.id = i.guest_account_id
INNER JOIN core_data_models.dim_unit AS u ON u.id = i.unit_id
INNER JOIN flatbook.inquiries AS inq ON inq.id = i.inquiry_id AND i.table_source = 'inquiries'
LEFT JOIN ts_check AS ts ON ts.inquiry_id = i.inquiry_id
LEFT JOIN listing_ad_name AS ba ON ba.building_id = u.building_id
LEFT JOIN flatbook_ad_name AS fa ON fa.building_id = u.building_id
LEFT JOIN countries AS c ON c.account_id = a.id
WHERE r.is_csat_survey
  AND i.check_out_dt > '6/30/2021'
  AND r.feedback_date = dateadd('day', -1, current_date)
  AND i.table_source IN ('inquiries')
  AND i.inquiry_type IN ('GuestInquiry')
  AND (a.trust_and_safety_state IN ('trusted', 'approved')
    OR a.trust_and_safety_state IS NULL)
  AND i.guest_account_id IS NOT NULL
  AND a.email NOT LIKE '%sonder.com%'
  AND i.state_derived = 'booked'
