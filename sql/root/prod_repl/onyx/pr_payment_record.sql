{{
    config(
        materialized="table"
    )
}}


WITH 
--get maximum departure date from exiting PR records not used -- remove once finalized
max_departure_date AS 
(
SELECT to_date(max(pr.departure_date),'YYYYMMDD') AS last_departure_date
FROM {{ source('onyx','pr_payment_record') }} pr
),

--this is to get all the hotelnet inquries
 hotelnet_booking AS 
 (
  SELECT DISTINCT
  ota.inquiry_id
  ,ota.channel_fee
  ,ota.channel_booking_details:source::string as booking_source
  --FROM {{ source('flatbook','ota_reservations')}} ota
  FROM prod_repl.REVCORE_STAGING_PUBLIC.ota_reservations ota
  WHERE lower(channel_booking_details:channel) = 'hotelnet'
 ),
--parent inquiry level details from CDM
inquiry_details AS 
(SELECT DISTINCT 
   fa.parent_inquiry_id
 , f.inquiry_id
 , f.unit_id
 , f.booking_id
 , TO_CHAR(f.check_in_dt,'YYYYMMDD') AS check_in_dt
 , TO_CHAR(f.check_out_dt,'YYYYMMDD') AS check_out_dt
 , TO_CHAR(COALESCE(f.booked_at,f.created_at),'YYYYMMDD') AS booked_at
 , f.length_of_stay
 , f.room_local
 , f.currency_code
 , case when f.state = 'booked' then f.state
        when f.cancelled_date is not NULL then 'cancelled'
        else f.state end as state
 , f.cancelled_date
 FROM hotelnet_booking h 
 JOIN {{ source('core_data_models','fact_inquiry_adjustment')}} fa ON h.inquiry_id = fa.parent_inquiry_id
 JOIN {{ source('core_data_models','fact_inquiry')}} f ON fa.parent_inquiry_id = f.inquiry_id
 --CROSS JOIN  max_departure_date dt
 WHERE fa.check_out_dt < to_date('{{ var("run_date") }}','YYYYMMDD') 
 --fa.parent_inquiry_id IS NOT NULL AND 
 --fa.check_out_dt >  dt.last_departure_date AND  
 ),

--this is to get channel commission percentage
channel_commission_percentage AS
(SELECT DISTINCT
  r.id AS inquiry_id
  ,r.internal_id
  ,r.external_id
  ,r.channel_info:commission_percentage AS commission_percentage
  --FROM {{ source('otautomate_public','rates')}} r
  FROM staging_repl.listing_public.RATES r
  WHERE channel = 'hotelnet'
),

--this CTE is to get inquiries details from flatbook 
flatbook_inquiries AS
(SELECT DISTINCT
f.id
,f.name
,f.internal_rate_id
,f.website
--FROM {{ source('flatbook','inquiries' )}} f 
FROM prod_repl.REVCORE_STAGING_PUBLIC.inquiries f
JOIN inquiry_details i ON f.id = i.parent_inquiry_id
),
  
--this is to get agency ID
 iata_number AS
 (SELECT DISTINCT
  ota.inquiry_id
  ,value:Reference::string AS agency_id
 -- FROM {{ source('flatbook','ota_reservations')}} ota
  FROM prod_repl.REVCORE_STAGING_PUBLIC.ota_reservations ota
  ,lateral flatten( input => channel_booking_Details:external_references)
  WHERE value:Type::string = 'IATA'
 ),

--this is to get booking ID
booking_id AS
 (SELECT DISTINCT
  ota.inquiry_id
  ,value:Reference::string AS  booking_id
  --FROM {{ source('flatbook','ota_reservations')}} ota
  FROM prod_repl.REVCORE_STAGING_PUBLIC.ota_reservations ota
  , lateral flatten( input => channel_booking_Details:external_references)
  WHERE value:Type::string = 'CRS'
 ),
 
--get the inquiry payment status for commission payment state not used -- remove once finalized
 invoice_state AS
 ( SELECT DISTINCT r.inquiry_id
  , r.invoice_state
  FROM {{ source('core_data_models','fact_revenue' )}} r
  JOIN inquiry_details f ON f.inquiry_id = r.inquiry_id
 ),

 --CTE to get booking source from mapping provided by Onyx
 
 booking_source as 
 (SELECT DISTINCT 
  b.code_value
  ,b.code_desc
  FROM {{ source('utils','onyx_codes')}} b
  WHERE code_type = 'BOOKINGSOURCE'
 )

SELECT DISTINCT 
 'PR' AS record_type
,'01' AS payment_record_type
,'A' AS action_code
,LPAD(f.parent_inquiry_id,12,0) AS payment_record_number 
,'SO' AS brand_code
--,lpad(f.unit_id,10,0) AS property_id
,to_varchar(f.unit_id) AS property_id
,b.code_value AS booking_source 
,left(bi.booking_id,12) AS primary_confirmation_number --need to check for GDS booking_ids
,'' AS secondary_confirmation_number 
,'' AS cancellation_number 
,'' AS cancellation_origination_code
,'' AS corporate_id_number
,left(ota.agency_id,8) AS agency_id 
,COALESCE(split_part(i.name,' ',-1),'') AS guest_last_name
,split_part(i.name,' ',1) as guest_first_name
,'' AS PNR_number
,'' AS GNR_number
,'' AS GNR_sequence
,CASE WHEN f.state = 'cancelled' 
      THEN '4' 
      WHEN (c.commission_percentage = '000000' OR c.commission_percentage IS NULL )
      THEN '3'
      ELSE '1' END as record_status_code
,'' AS record_reason_code
,f.check_in_dt AS arrival_date
,f.check_out_dt AS departure_date
,f.booked_at AS booking_date
,'' AS room_type
,COALESCE(f.length_of_stay,1) AS number_of_nights
,1 AS number_of_rooms
,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local,'S000000000000.00'),'.',''),'+','0'),'000000000000000') AS total_revenue
,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local*c.commission_percentage,'S000000000000.00'),'.',''),'+','0'),'000000000000000') AS gross_commission_due --get commission percentage
,'000000000000000' AS adjustment_amount --only not equal to 0 for updates in case wrong amount was send
,CASE WHEN adjustment_amount = '000000000000000' 
    THEN COALESCE(REPLACE(REPLACE(to_varchar(f.room_local*c.commission_percentage,'S000000000000.00'),'.',''),'+','0'),'000000000000000') 
 ELSE COALESCE(REPLACE(REPLACE(to_varchar(adjustment_amount*c.commission_percentage,'S000000000000.00'),'.',''),'+','0'),'000000000000000') 
 END AS net_commission_due 
,TRIM(to_varchar(COALESCE(c.commission_percentage*1000000,000000),'000000'),' ') AS commission_percentage
,'000000000000000' AS commission_flat_amount
,COALESCE(f.currency_code,'USD') AS transaction_currency_code
,'000' AS total_tax_records
,'000000000000000' AS total_tax_amount
,'' AS  rate_plan_code
,'' AS  promotion_code
,'||' AS  record_end
--,to_date('{{ var("run_date") }}','YYYYMMDD') AS snapshot_date
FROM inquiry_details f
JOIN hotelnet_booking hnb ON hnb.inquiry_id = f.parent_inquiry_id
LEFT JOIN flatbook_inquiries i ON f.parent_inquiry_id = i.id
LEFT JOIN channel_commission_percentage c ON c.internal_id = i.internal_rate_id
LEFT JOIN iata_number ota ON f.parent_inquiry_id = ota.inquiry_id 
LEFT JOIN booking_id bi ON f.parent_inquiry_id = bi.inquiry_id
LEFT JOIN booking_source b ON hnb.booking_source = b.code_desc
where f.state in ('cancelled','booked')

