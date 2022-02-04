{{
    config(
        materialized="table"
    )
}}


WITH
--get maximum departure date from exiting PR records not used -- remove once finalized
max_departure_date AS
(
  SELECT TO_DATE(MAX(pr.departure_date), 'YYYYMMDD') AS last_departure_date
  FROM {{ source('onyx','pr_payment_record') }} AS pr
)

--this is to get all the hotelnet inquries
, hotelnet_booking AS
(
  SELECT DISTINCT
    ota.inquiry_id
    , ota.channel_fee
    , ota.channel_booking_details:source::string AS booking_source
    , TRIM(SPLIT_PART(value:Description::string,'-',1),' ') as external_id
  FROM {{ source('flatbook','ota_reservations')}} AS ota
  , LATERAL FLATTEN( input => channel_booking_Details:nightly_rates)
  WHERE LOWER(channel_booking_details:channel) = 'hotelnet'
)

--parent inquiry level details from CDM
, inquiry_details AS
(SELECT DISTINCT
    fa.parent_inquiry_id
    , f.inquiry_id
    , f.unit_id
    , f.booking_id
    , TO_CHAR(f.check_in_dt, 'YYYYMMDD') AS check_in_dt
    , TO_CHAR(f.check_out_dt, 'YYYYMMDD') AS check_out_dt
    , TO_CHAR(COALESCE(f.booked_at, f.created_at), 'YYYYMMDD') AS booked_at
    , f.length_of_stay
    , f.currency_code
        -- for late cancellation we need to send total_local else we will be sending room_local
    , CASE WHEN f.cancelled_date IS NOT NULL
           THEN f.total_local
           ELSE f.room_local END AS room_local
    , CASE WHEN f.state_derived = 'booked' THEN f.state_derived
                 WHEN f.cancelled_date IS NOT NULL THEN 'cancelled'
       ELSE f.state_derived END AS state_derived
    , f.cancelled_date
  FROM hotelnet_booking AS h
  JOIN {{ source('core_data_models','fact_inquiry_adjustment')}} AS fa ON h.inquiry_id = fa.parent_inquiry_id
  JOIN {{ source('core_data_models','fact_inquiry')}} AS f ON fa.inquiry_id = f.inquiry_id
  WHERE fa.check_out_dt < TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
  -- In september we paid commission to Hotelnet manually, this filter will send all the checkouts starting August 2021
  AND f.check_out_dt >='2021-08-01'
)

--this is to get channel commission percentage
, channel_commission_percentage AS
(SELECT DISTINCT
   r.internal_id
  , r.external_id
  , r.channel_info:commission_percentage AS commission_percentage
  FROM {{ source('otautomate_public','rates')}} AS r
  WHERE channel = 'hotelnet'
)

--this CTE is to get inquiries details from flatbook 
, flatbook_inquiries AS
(SELECT DISTINCT
  f.id
  , TRIM(f.name) as name
  , f.internal_rate_id
  , f.website
  FROM {{ source('flatbook','inquiries' )}} AS f
  JOIN inquiry_details AS i ON f.id = i.inquiry_id
)

--this is to get agency ID
, iata_number AS
(SELECT DISTINCT
  ota.inquiry_id
  , value:Reference::string AS agency_id
  FROM {{ source('flatbook','ota_reservations')}} AS ota
  , LATERAL FLATTEN( input => channel_booking_Details:external_references)
  WHERE value:Type::string = 'IATA'
)

--this is to get booking ID
, booking_id AS
(SELECT DISTINCT
  ota.inquiry_id
  , value:Reference::string AS booking_id
  FROM {{ source('flatbook','ota_reservations')}} AS ota
  , LATERAL FLATTEN( input => channel_booking_Details:external_references)
  WHERE value:Type::string = 'CRS'
)

 --CTE to get booking source from mapping provided by Onyx

, booking_source AS
(SELECT DISTINCT
    b.code_value
    , b.code_desc
  FROM {{ source('utils','onyx_codes')}} AS b
  WHERE code_type = 'BOOKINGSOURCE'
)

SELECT DISTINCT
  'PR' AS record_type
  , '01' AS payment_record_type
  , 'A' AS action_code
  , LPAD(f.inquiry_id, 12, 0) AS payment_record_number
  , 'SO' AS brand_code
  , TO_VARCHAR(f.unit_id) AS property_id
  -- if booking source is not present then OTH for other source
  , COALESCE(b.code_value, 'OTH') AS booking_source
  , LEFT(bi.booking_id, 12) AS primary_confirmation_number --need to check for GDS booking_ids
  , '' AS secondary_confirmation_number
  , '' AS cancellation_number
  , '' AS cancellation_origination_code
  , '' AS corporate_id_number
  , CASE WHEN hnb.external_id = 'BAR'
         THEN '00534184' 
         ELSE LEFT(ota.agency_id, 8) 
         END AS agency_id
  , COALESCE(SPLIT_PART(i.name, ' ', -1), '') AS guest_last_name
  , SPLIT_PART(i.name, ' ', 1) AS guest_first_name
  , '' AS PNR_number
  , '' AS GNR_number
  , '' AS GNR_sequence
  , CASE WHEN f.state_derived = 'cancelled'
      THEN '4'
     WHEN (c.commission_percentage = '000000' OR c.commission_percentage IS NULL )
      THEN '3'
     ELSE '1' END AS record_status_code
  , '' AS record_reason_code
  , f.check_in_dt AS arrival_date
  , f.check_out_dt AS departure_date
  , f.booked_at AS booking_date
  , '' AS room_type
  , COALESCE(f.length_of_stay, 1) AS number_of_nights
  , 1 AS number_of_rooms
  , COALESCE(
    REPLACE(REPLACE(TO_VARCHAR(f.room_local, 'S000000000000.00'), '.', ''), '+', '0')
    , '000000000000000'
  ) AS total_revenue
  --get commission percentage
  , COALESCE(
    REPLACE(
      REPLACE(TO_VARCHAR(f.room_local * c.commission_percentage, 'S000000000000.00'), '.', '')
      , '+'
      , '0'
    )
    , '000000000000000'
  ) AS gross_commission_due
  --only not equal to 0 for updates in case wrong amount was send
  , '000000000000000' AS adjustment_amount
  , CASE WHEN adjustment_amount = '000000000000000'
      THEN COALESCE(
        REPLACE(
          REPLACE(TO_VARCHAR(f.room_local * c.commission_percentage, 'S000000000000.00'), '.', '')
          , '+'
          , '0'
        )
        , '000000000000000'
      )
    ELSE
      COALESCE(
        REPLACE(
          REPLACE(
            TO_VARCHAR(adjustment_amount * c.commission_percentage, 'S000000000000.00'), '.', ''
          )
          , '+'
          , '0'
        )
        , '000000000000000'
      )
  END AS net_commission_due
  , TRIM(
    TO_VARCHAR(COALESCE(c.commission_percentage * 1000000, 000000), '000000'), ' '
  ) AS commission_percentage
  , '000000000000000' AS commission_flat_amount
  , COALESCE(f.currency_code, 'USD') AS transaction_currency_code
  , '000' AS total_tax_records
  , '000000000000000' AS total_tax_amount
  , '' AS rate_plan_code
  , '' AS promotion_code
FROM inquiry_details AS f
JOIN hotelnet_booking AS hnb ON hnb.inquiry_id = f.parent_inquiry_id
LEFT JOIN flatbook_inquiries AS i ON f.inquiry_id = i.id
LEFT JOIN channel_commission_percentage AS c ON c.internal_id = i.internal_rate_id
                                             AND c.external_id = hnb.external_id 
LEFT JOIN iata_number AS ota ON f.parent_inquiry_id = ota.inquiry_id
LEFT JOIN booking_id AS bi ON f.parent_inquiry_id = bi.inquiry_id
LEFT JOIN booking_source AS b ON hnb.booking_source = b.code_desc
WHERE f.state_derived IN ('cancelled', 'booked')
-- This filter is to exclude all the test bookings sent by Hotelnet
AND ota.agency_id <> '11111111'

