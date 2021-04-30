{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}


SELECT DISTINCT
  'PA' AS Record_Type
  , LPAD(ota.inquiry_id, 12, 0) AS Payment_Record_Number
  , 'SO' AS Brand_Code
  , COALESCE(REPLACE(CHANNEL_BOOKING_DETAILS:travel_agency.NAME, '"'), 'TRIPACTIONS'
  ) AS Agency_Name
  , '1501 PAGE MILL RD' AS Agency_Address_1
  , '' AS Agency_Address_2
  , '' AS Agency_Address_3
  , 'PALO ALTO' AS Agency_City
  , 'CA' AS Agency_State_Code
  , 'US' AS Agency_Country_Code
  , '94304' AS Agency_Postal_Code
  , COALESCE(CHANNEL_BOOKING_DETAILS:travel_agency.Phone, '') AS Agency_Phone_Number
  , 'USD' AS Agency_Payment_Currency
  , to_date('{{ var("run_date") }}', 'YYYYMMDD') AS SNAPSHOT_DATE
FROM
  {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr
JOIN
  {{ source('flatbook', 'ota_reservations')}} AS ota
  ON pr.payment_record_number = LPAD(ota.inquiry_id, 12, 0)
WHERE
  pr.snapshot_date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
