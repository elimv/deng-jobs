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
    , LPAD(ota.inquiry_id, 12, 0) AS payment_record_number
    , 'SO' AS brand_code
    , TRIM(SPLIT_PART(value:Description::string, '-', 1), ' ') AS external_id
    , prod_repl.utils.get_agency_address(external_id, 'Hotelnet Srl', CHANNEL_BOOKING_DETAILS:travel_agency.Name) AS agency_name
    , prod_repl.utils.get_agency_address(external_id, 'Milano', CHANNEL_BOOKING_DETAILS:travel_agency.City) AS agency_city
    , prod_repl.utils.get_agency_address(external_id, 'Disiplini, 9', CHANNEL_BOOKING_DETAILS:travel_agency.Address) AS agency_address
    --State is not present but to make it consistent and avoid hardcoding I added this.
    , prod_repl.utils.get_agency_address(external_id, '', CHANNEL_BOOKING_DETAILS:travel_agency.State) AS agency_state_code
    , prod_repl.utils.get_agency_address(external_id, 'Italy', CHANNEL_BOOKING_DETAILS:travel_agency.Country) AS agency_country_code    
    , prod_repl.utils.get_agency_address(external_id, '20123', CHANNEL_BOOKING_DETAILS:travel_agency.Postcode) AS agency_postal_code
    , prod_repl.utils.get_agency_address(external_id, '', CHANNEL_BOOKING_DETAILS:travel_agency.Phone) AS agency_phone_number
    , 'USD' AS agency_payment_currency
    , TO_DATE('{{ var("run_date") }}', 'YYYYMMDD') AS snapshot_date
  FROM
    {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr
  JOIN
    {{ source('flatbook', 'ota_reservations')}} AS ota
    ON pr.payment_record_number = LPAD(ota.inquiry_id, 12, 0)
  , LATERAL FLATTEN( input =>CHANNEL_BOOKING_DETAILS:nightly_rates)
  WHERE
    pr.snapshot_date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
)

SELECT pa.record_type
  , pa.payment_record_number
  , pa.brand_code
  , pa.agency_name
  , SUBSTR(SPLIT_PART(pa.agency_address, '-', 1), 1) AS agency_Address_1
  , '' AS agency_Address_2
  , '' AS agency_Address_3
  , (
    LENGTH(
      SPLIT_PART(pa.agency_address, '-', 2)
    ) - LENGTH(
      SPLIT_PART(SPLIT_PART(pa.agency_address, '-', 2), ' ', -3)
    ) - LENGTH(SPLIT_PART(SPLIT_PART(pa.agency_address, '-', 2), ' ', -2)) - 3
  ) AS LONG
  , COALESCE(pa.agency_city, LPAD(SPLIT_PART(pa.agency_address, '-', 2), LONG, '')) AS agency_city
  , COALESCE(
    COALESCE(pa.agency_state_code, SPLIT_PART(SPLIT_PART(pa.agency_address, '-', 2), ' ', -3)), ''
  )
  AS agency_state_code
  , COALESCE(pa.agency_country_code, SPLIT_PART(pa.agency_address, '-', 3)) AS agency_country_code
  , COALESCE(
    COALESCE(pa.agency_postal_code, SPLIT_PART(SPLIT_PART(pa.agency_address, '-', 2), ' ', -2)), ''
  )
  AS agency_postal_code
  , pa.agency_phone_number
  , pa.agency_payment_currency
  , pa.snapshot_date
FROM agency_information AS pa
