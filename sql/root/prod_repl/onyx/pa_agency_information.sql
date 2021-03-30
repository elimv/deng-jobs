{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}


SELECT DISTINCT
   'PA' AS Record_Type,
   Lpad(ota.inquiry_id, 12, 0) AS Payment_Record_Number,
   'SO' AS Brand_Code,
   Coalesce(replace(CHANNEL_BOOKING_DETAILS:travel_agency.NAME, '"'), 'AMERICAN EXPRESS VOYAGES D AFF') AS Agency_Name,
   Coalesce(replace(CHANNEL_BOOKING_DETAILS:travel_agency.address, '"'), '78 QUAI MARCEL DASSAULT 92552') AS Agency_Address_1,
   '' AS Agency_Address_2,
   '' AS Agency_Address_3,
   Coalesce(replace(CHANNEL_BOOKING_DETAILS:travel_agency.city, '"'), 'Saint Cloud') AS Agency_City,
   Coalesce(replace(CHANNEL_BOOKING_DETAILS:travel_agency.state, '"'), '') AS Agency_State_Code,
   Coalesce(replace(CHANNEL_BOOKING_DETAILS:travel_agency.country, '"'), 'FR') AS Agency_Country_Code,
   Coalesce(replace(CHANNEL_BOOKING_DETAILS:travel_agency.postcode, '"'), '') AS Agency_Postal_Code,
   Coalesce(regexp_replace(CHANNEL_BOOKING_DETAILS:travel_agency.phone, '\\D'),'') AS Agency_Phone_Number,
   'USD' as Agency_Payment_Currency,
   --Coalesce(pr.transaction_currency_code, 'USD') AS Agency_Payment_Currency,
   to_date('{{ var("run_date") }}', 'YYYYMMDD') AS SNAPSHOT_DATE 
FROM
   {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} pr 
   JOIN
      --{{ source('flatbook', 'ota_reservations')}} ota 
      prod_repl.REVCORE_STAGING_PUBLIC.ota_reservations ota
      ON pr.payment_record_number = Lpad(ota.inquiry_id, 12, 0) 
WHERE
   pr.snapshot_date = to_date('{{ var("run_date") }}', 'YYYYMMDD')