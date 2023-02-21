WITH collections AS (
  WITH title_listing AS (
    SELECT REGEXP_REPLACE(NAME, '\\D') AS listing_id
      , content AS title_name
      , NAME
    FROM
      otautomate_public.templates
    WHERE NAME LIKE '%title%'
  )

  SELECT
    listings.id AS listing_id
    , COALESCE(listables.BUILDING_ID, lis.BUILDING_ID) AS BUILDING_ID
    , COALESCE(listables.MARKET, lis.MARKET) AS MARKET
    , ac.name AS account
    , MAX(CASE WHEN listings.type ILIKE '%airbnb%' AND tl.title_name IS NOT NULL THEN tl.title_name
                    WHEN
          listings.type ILIKE '%airbnb%' AND col.HERO_LISTABLE_ID IS NOT NULL THEN lis.ad_name
        ELSE REPLACE(REPLACE(listings.internal_ref, 'AIRBNB - ', ''), 'AIRBNB-', '')
      END) AS Airbnb_title
    , MAX(CASE WHEN listings.type ILIKE '%airbnb%'
                    THEN listings.CHANNEL_IDS:listing_id END) AS Airbnb_ID
  FROM
    otautomate_public.listings
  LEFT JOIN otautomate_public.collections_listings AS cl ON cl.listing_id = listings.id
  LEFT JOIN otautomate_public.collections ON collections.id = cl.collection_id
  LEFT JOIN otautomate_public.representations AS r ON r.collection_id = collections.id
  LEFT JOIN otautomate_public.listables ON listables.id = r.listable_id
  LEFT JOIN title_listing AS tl ON tl.listing_id = listings.id
  LEFT JOIN otautomate_public.collections AS col ON col.id = listings.HERO_COLLECTION_ID
  LEFT JOIN otautomate_public.listables AS lis ON lis.id = col.HERO_LISTABLE_ID
  LEFT JOIN otautomate_public.accounts AS ac ON ac.id = listings.ACCOUNT_ID
  WHERE
    listings.active = TRUE
    AND collections.active = TRUE
    AND COALESCE(listings._FIVETRAN_DELETED,FALSE) = FALSE
    AND COALESCE(cl._FIVETRAN_DELETED,FALSE) = FALSE
    AND COALESCE(collections._FIVETRAN_DELETED,FALSE) = FALSE
    AND COALESCE(listables._FIVETRAN_DELETED,FALSE) = FALSE
    AND COALESCE(col._FIVETRAN_DELETED,FALSE) = FALSE
    AND COALESCE(lis._FIVETRAN_DELETED,FALSE) = FALSE
    AND COALESCE(r._FIVETRAN_DELETED,FALSE) = FALSE
    AND listings.type ILIKE '%airbnb%'
  GROUP BY
    1, 2, 3, 4
)

, inquiries AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY confirmation_code ORDER BY booked_at) AS rn
  FROM flatbook.inquiries AS i
  WHERE state = 'booked'
)

, ota_reviews AS (

  SELECT DISTINCT
    REPLACE(scores.value:category, '""') AS category, scores.value:rating AS rating, rev.*
  FROM otautomate_public.reviews AS rev, LATERAL FLATTEN( input => rev.SCORES) AS scores
  WHERE rev.CHANNEL ILIKE '%airbnb%' and BY_SONDER = 'False'
)

, ota_reviews_pivot AS (
  SELECT
    ID
    , EXTERNAL_GUEST_ID
    , SCORES
    , EXTERNAL_REVIEW_ID
    , LISTING_ID
    , EXTERNAL_RESERVATION_ID
    , CHANNEL
    , CONTENT
    , REPLY
    , FEEDBACK
    , SUBMIT_DATE
    , REPLY_DATE
    , CREATED_AT
    , UPDATED_AT
    , BY_SONDER
    , ACCOUNT_ID
    , _FIVETRAN_SYNCED
    , _FIVETRAN_DELETED
    , OVERALL_SCORE
    , BOOKING_ID
    , ("'accuracy'" * 2) AS accuracy_rating
    , ("'checkin'"  * 2) AS checkin_rating
    , ("'cleanliness'"  * 2) AS cleanliness_rating
    , ("'communication'" * 2) AS communication_rating
    , ("'location'" * 2) AS location_rating
    , ("'value'" * 2) AS value_rating
  FROM ota_reviews
  PIVOT(
    MAX(
      rating
    ) FOR category IN ('accuracy', 'checkin', 'cleanliness', 'communication', 'location', 'value')
  )
)


SELECT
DISTINCT c.building_id
  , c.listing_id
  , c.airbnb_title AS primary_collection_name
  , c.account
  , c.MARKET
  , r.submit_date AS submitted_at
  , i.id AS inquiry_id
  , i.confirmation_code AS reservation_confirmation_code
  , i.check_in_dt
  , i.check_out_dt
  , r.accuracy_rating
  , r.checkin_rating
  , r.cleanliness_rating, r.communication_rating, r.location_rating, r.value_rating
  , r.OVERALL_SCORE AS overall_rating
  , r.feedback AS private_feedback
  , r.content AS public_review
  , concat('https://admin.sonder.com/inquiries/',i.id) as inquiry_link
FROM
  collections AS c
JOIN ota_reviews_pivot AS r ON r.listing_id = c.listing_id
JOIN inquiries AS i ON i.confirmation_code = r.external_reservation_id AND i.rn = 1
WHERE r.UPDATED_AT::date = DATEADD('day', -1, CURRENT_DATE)
