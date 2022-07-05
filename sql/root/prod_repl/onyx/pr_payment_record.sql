{{
    config(
        materialized="table"
    )
}}

WITH
inquiry_revenue AS
(
    SELECT date_status_id as inquiry_id,
    sum(base_rev_local) as base_rev_local
    from {{ source('core_data_models','agg_unit_economics_daily_local')}}
    where table_source='inquiries'
    group by date_status_id
)
, gds_inquiries_parent AS
(SELECT DISTINCT
    fact_inquiry.inquiry_id
    , TRIM(inquiries.name) as name
    , inquiries.unit_id
    , gds_booking_informations.channel_booking_id
    , TO_CHAR(inquiries.check_in_dt, 'YYYYMMDD') AS check_in_dt
    , TO_CHAR(inquiries.check_out_dt, 'YYYYMMDD') AS check_out_dt
    , TO_CHAR(COALESCE(inquiries.booked_at, inquiries.created_at), 'YYYYMMDD') AS booked_at
    , fact_inquiry.length_of_stay
    , fact_inquiry.currency_code
    , gds_booking_informations.commission_percentage
    , gds_booking_informations.source
    , gds_booking_informations.rate_id
    , gds_booking_informations.channel
    , gds_booking_informations.agency_iata_number
        -- for late cancellation we need to send total_local else we will be sending room_local
    , CASE WHEN fact_inquiry.cancelled_date IS NOT NULL THEN fact_inquiry.total_local
           WHEN inquiries.check_out_dt<'2022-06-01' THEN fact_inquiry.room_local
        -- fact_inquiry.room_local includes base fee, discounts and cleaning fees. Since we do not pay commissions on cleaning fees this needs to be removed.
        --Asana task - https://app.asana.com/0/1202067375024154/1202446404034939/f
           ELSE inquiry_revenue.base_rev_local END AS room_local
    , CASE WHEN fact_inquiry.state_derived = 'booked' THEN fact_inquiry.state_derived
                 WHEN fact_inquiry.cancelled_date IS NOT NULL THEN 'cancelled'
       ELSE fact_inquiry.state_derived END AS state_derived
  FROM {{ source('otautomate_public','gds_booking_informations') }} AS gds_booking_informations
  JOIN {{ source('utils','onyx_codes')}} AS onyx_codes on gds_booking_informations.channel = onyx_codes.code_desc and onyx_codes.code_type = 'CHANNELRENTALSITEMAPPING'
  JOIN {{ source('flatbook','inquiries' )}} AS inquiries on inquiries.external_booking_id = gds_booking_informations.channel_booking_id and inquiries.rental_site_id::varchar = onyx_codes.code_value
  JOIN {{ source('core_data_models','fact_inquiry_adjustment')}} AS fact_inquiry_adjustment ON inquiries.id = fact_inquiry_adjustment.inquiry_id
  JOIN {{ source('core_data_models','fact_inquiry')}} AS fact_inquiry ON inquiries.id = fact_inquiry.inquiry_id
  JOIN inquiry_revenue on inquiries.id = inquiry_revenue.inquiry_id
  WHERE inquiries.check_out_dt < TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
  -- In september we paid commission to Hotelnet manually, this filter will send all the checkouts starting August 2021
  AND inquiries.check_out_dt >='2021-08-01'
  --filtering out all Hotelnet channel inquiries as we move away from Hotelnet. Related Asana Task - https://app.asana.com/0/1202067375024154/1202447586282881/f
  --this filter was added in June 2022. Commissions for Hotelnet for June were manually adjusted by AP team
  AND gds_booking_informations.channel!='Hotelnet'
  AND inquiries.external_booking_id is not null and inquiries.external_booking_id not in ('','0.00')
),
--This CTE obtains the above information for specific child inquiries whose confirmation code is null
--and hence could not be connected directly from gds_booking_informations
gds_inquiries_child AS
(
SELECT DISTINCT
    fact_inquiry.inquiry_id
    , TRIM(inquiries.name) as name
    , inquiries.unit_id
    , gds_booking_informations.channel_booking_id
    , TO_CHAR(inquiries.check_in_dt, 'YYYYMMDD') AS check_in_dt
    , TO_CHAR(inquiries.check_out_dt, 'YYYYMMDD') AS check_out_dt
    , TO_CHAR(COALESCE(inquiries.booked_at, inquiries.created_at), 'YYYYMMDD') AS booked_at
    , fact_inquiry.length_of_stay
    , fact_inquiry.currency_code
    , gds_booking_informations.commission_percentage
    , gds_booking_informations.source
    , gds_booking_informations.rate_id
    , gds_booking_informations.channel
    , gds_booking_informations.agency_iata_number
        -- for late cancellation we need to send total_local else we will be sending room_local
    , CASE WHEN fact_inquiry.cancelled_date IS NOT NULL THEN fact_inquiry.total_local
           WHEN inquiries.check_out_dt<'2022-06-01' THEN fact_inquiry.room_local
        -- fact_inquiry.room_local includes base fee, discounts and cleaning fees. Since we do not pay commissions on cleaning fees this needs to be removed.
        --Asana task - https://app.asana.com/0/1202067375024154/1202446404034939/f
           ELSE inquiry_revenue.base_rev_local END AS room_local
    , CASE WHEN fact_inquiry.state_derived = 'booked' THEN fact_inquiry.state_derived
                 WHEN fact_inquiry.cancelled_date IS NOT NULL THEN 'cancelled'
       ELSE fact_inquiry.state_derived END AS state_derived
  FROM {{ source('otautomate_public','gds_booking_informations') }} AS gds_booking_informations
  JOIN {{ source('utils','onyx_codes')}} AS onyx_codes on gds_booking_informations.channel = onyx_codes.code_desc and onyx_codes.code_type = 'CHANNELRENTALSITEMAPPING'
  JOIN {{ source('flatbook','inquiries' )}} AS parent_inquiries on parent_inquiries.external_booking_id = gds_booking_informations.channel_booking_id and parent_inquiries.rental_site_id::varchar = onyx_codes.code_value
  JOIN {{ source('flatbook','inquiries' )}} AS inquiries on inquiries.referring_inquiry_id = parent_inquiries.id and inquiries.rental_site_id = parent_inquiries.rental_site_id and (inquiries.external_booking_id is null or inquiries.external_booking_id in ('','0.00'))
  JOIN {{ source('core_data_models','fact_inquiry_adjustment')}} AS fact_inquiry_adjustment ON inquiries.id = fact_inquiry_adjustment.inquiry_id
  JOIN {{ source('core_data_models','fact_inquiry')}} AS fact_inquiry ON inquiries.id = fact_inquiry.inquiry_id
  JOIN inquiry_revenue on inquiries.id = inquiry_revenue.inquiry_id
  WHERE inquiries.check_out_dt < TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
  -- In september we paid commission to Hotelnet manually, this filter will send all the checkouts starting August 2021
  AND inquiries.check_out_dt >='2021-08-01'
   --filtering out all Hotelnet channel inquiries as we move away from Hotelnet. Related Asana Task - https://app.asana.com/0/1202067375024154/1202447586282881/f
  --this filter was added in June 2022. Commissions for Hotelnet for June were manually adjusted by AP team
  AND gds_booking_informations.channel!='Hotelnet'

),
gds_inquiry_details AS
(
select * from gds_inquiries_parent
union
select * from gds_inquiries_child
)


SELECT DISTINCT
  'PR' AS record_type
  , '01' AS payment_record_type
  , 'A' AS action_code
  , LPAD(gds.inquiry_id, 12, 0) AS payment_record_number
  , 'SO' AS brand_code
  , TO_VARCHAR(gds.unit_id) AS property_id
  -- if booking source is not present then OTH for other source
  , COALESCE(booking_sources.code_value, 'OTH') AS booking_source
  , LEFT(gds.channel_booking_id, 12) AS primary_confirmation_number
  , '' AS secondary_confirmation_number
  , '' AS cancellation_number
  , '' AS cancellation_origination_code
  , '' AS corporate_id_number
  , CASE WHEN  gds.channel = 'Hotelnet' and rates.external_id = 'BAR'
         THEN '00534184'
         ELSE LEFT(gds.agency_iata_number, 8)
         END AS agency_id
  , COALESCE(SPLIT_PART(gds.name, ' ', -1), '') AS guest_last_name
  , SPLIT_PART(gds.name, ' ', 1) AS guest_first_name
  , '' AS PNR_number
  , '' AS GNR_number
  , '' AS GNR_sequence
  , CASE WHEN gds.state_derived = 'cancelled'
      THEN '4'
     WHEN coalesce(gds.commission_percentage,0) = 0
      THEN '3'
     ELSE '1' END AS record_status_code
  , '' AS record_reason_code
  , gds.check_in_dt AS arrival_date
  , gds.check_out_dt AS departure_date
  , gds.booked_at AS booking_date
  , '' AS room_type
  , COALESCE(gds.length_of_stay, 1) AS number_of_nights
  , 1 AS number_of_rooms
  , COALESCE(
    REPLACE(REPLACE(TO_VARCHAR(gds.room_local, 'S000000000000.00'), '.', ''), '+', '0')
    , '000000000000000'
  ) AS total_revenue
  --get commission percentage
  , COALESCE(
    REPLACE(
      REPLACE(TO_VARCHAR(gds.room_local * gds.commission_percentage, 'S000000000000.00'), '.', '')
      , '+'
      , '0'
    )
    , '000000000000000'
  ) AS gross_commission_due
  --only not equal to 0 for updates in case wrong amount was send
  , '000000000000000' AS adjustment_amount
  , COALESCE(
    REPLACE(
      REPLACE(TO_VARCHAR(gds.room_local * gds.commission_percentage, 'S000000000000.00'), '.', '')
      , '+'
      , '0'
    )
    , '000000000000000'
  ) AS net_commission_due
  , TRIM(
    TO_VARCHAR(COALESCE(gds.commission_percentage * 1000000, 000000), '000000'), ' '
  ) AS commission_percentage
  , '000000000000000' AS commission_flat_amount
  , COALESCE(gds.currency_code, 'USD') AS transaction_currency_code
  , '000' AS total_tax_records
  , '000000000000000' AS total_tax_amount
  , '' AS rate_plan_code
  , '' AS promotion_code
FROM gds_inquiry_details gds
LEFT JOIN {{ source('utils','onyx_codes')}} AS booking_sources on booking_sources.code_desc = gds.source and booking_sources.code_type = 'BOOKINGSOURCE'
LEFT JOIN {{ source('otautomate_public','rates')}} AS rates on gds.rate_id = rates.id
WHERE gds.state_derived IN ('cancelled', 'booked')
-- This filter is to exclude all the test bookings sent by Hotelnet
AND gds.agency_iata_number <> '11111111'
