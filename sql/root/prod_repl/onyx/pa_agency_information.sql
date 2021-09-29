{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}

WITH agency_information AS
(
  SELECT DISTINCT
    'PA' AS record_type
    , pr.payment_record_number
    , 'SO' AS brand_code
    , TRIM(SPLIT_PART(value:Description::string, '-', 1), ' ') AS external_id
    -- Calling macro to check if it is public rate and populate hotelnet address details for those booking
    , {{ extract_agency_address('external_id', "Hotelnet Srl", 'CHANNEL_BOOKING_DETAILS:travel_agency.Name') }} AS agency_name
    , {{ extract_agency_address('external_id', "Milano", 'CHANNEL_BOOKING_DETAILS:travel_agency.City') }} AS agency_city
    , {{ extract_agency_address('external_id', "Disiplini, 9", 'CHANNEL_BOOKING_DETAILS:travel_agency.Address') }} AS agency_address
    --State is not present but to make it consistent and avoid hardcoding I added this.
    , {{ extract_agency_address('external_id', "", 'CHANNEL_BOOKING_DETAILS:travel_agency.State') }} AS agency_state_code 
    , {{ extract_agency_address('external_id', "IT", 'CHANNEL_BOOKING_DETAILS:travel_agency.Country') }} AS agency_country_code   
    , {{ extract_agency_address('external_id', "20123", 'CHANNEL_BOOKING_DETAILS:travel_agency.Postcode') }} AS agency_postal_code
    , {{ extract_agency_address('external_id', "", 'CHANNEL_BOOKING_DETAILS:travel_agency.Phone') }} AS agency_phone_number
    , 'USD' AS agency_payment_currency
    , TO_DATE('{{ var("run_date") }}', 'YYYYMMDD') AS snapshot_date
    , (
    LENGTH(
      SPLIT_PART(agency_address, '-', 2)
    ) - LENGTH(
      SPLIT_PART(SPLIT_PART(agency_address, '-', 2), ' ', -3)
    ) - LENGTH(SPLIT_PART(SPLIT_PART(agency_address, '-', 2), ' ', -2)) - 3
  ) AS city_length
  FROM
    {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr
-- Since we are sending inquiry level details to Onyx and ota_reservations have only parent inquiry, this join is used
-- to get parent inquiry id for each inquiry
  JOIN
    {{ source('core_data_models', 'fact_inquiry_adjustment')}} AS fia
    ON pr.payment_record_number = LPAD(fia.inquiry_id, 12, 0)
  JOIN
    {{ source('flatbook', 'ota_reservations')}} AS ota
    ON LPAD(fia.parent_inquiry_id, 12, 0) = LPAD(ota.inquiry_id, 12, 0)
  , LATERAL FLATTEN( input =>CHANNEL_BOOKING_DETAILS:nightly_rates)
  WHERE
    pr.snapshot_date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
)

SELECT pa.record_type
  , pa.payment_record_number
  , pa.brand_code
  , pa.agency_name
  , TRIM(SUBSTR(SPLIT_PART(pa.agency_address, '-', 1), 1)) AS agency_address_1
  , '' AS agency_Address_2
  , '' AS agency_Address_3
  -- Calling this macro to check if the value is NULL or blank and use data from address column accorrdingly
  , TRIM(COALESCE(
    {{ get_address_details('pa.agency_city', 'LPAD(SPLIT_PART(pa.agency_address,'"'-'"', 2), pa.city_length,'"''"')') }},
    '')) AS agency_city
  , TRIM(COALESCE(
    {{ get_address_details('pa.agency_state_code', 'SPLIT_PART(SPLIT_PART(pa.agency_address, '"'-'"', 2), '"' '"', -3)') }},
    '')) AS agency_state_code
  , TRIM(COALESCE(
    {{ get_address_details('pa.agency_country_code', 'SPLIT_PART(pa.agency_address,'"'-'"', 3)') }},
    '')) AS agency_country_code
  , TRIM(COALESCE(
    {{ get_address_details('pa.agency_postal_code', 'SPLIT_PART(SPLIT_PART(pa.agency_address, '"'-'"', 2), '"' '"', -2)') }},
    '')) AS agency_postal_code
  , pa.agency_phone_number
  , pa.agency_payment_currency
  , pa.snapshot_date
FROM agency_information AS pa
