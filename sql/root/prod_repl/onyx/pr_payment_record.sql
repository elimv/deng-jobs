{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}


WITH max_departure_date AS
(
SELECT to_date(max(pr.departure_date),'YYYYMMDD') AS last_departure_date
FROM {{ source('onyx','pr_payment_record') }} pr
),

inquiry_details AS 
(SELECT DISTINCT 
   fa.parent_inquiry_id
 , f.inquiry_id
 , f.unit_id
 , f.booking_id
 , TO_CHAR(f.check_in_dt,'YYYYMMDD') AS check_in_dt
 , TO_CHAR(f.check_out_dt,'YYYYMMDD') AS check_out_dt
 , TO_CHAR(f.booked_at,'YYYYMMDD') as booked_at
 , f.length_of_stay
 , f.room_local
 , f.currency_code
 , f.state
 FROM {{ source('core_data_models','fact_inquiry_adjustment')}} fa
 JOIN {{ source('core_data_models','fact_inquiry')}} f 
 ON fa.inquiry_id = f.inquiry_id
 CROSS JOIN  max_departure_date dt
 WHERE fa.parent_inquiry_id is NOT NULL and 
 fa.check_out_dt >  dt.last_departure_date and  
 -- fa.check_out_dt >  (to_date('{{ var("run_date") }}','YYYYMMDD') - 8) and 
 fa.check_out_dt < to_date('{{ var("run_date") }}','YYYYMMDD') 
 AND fa.state = 'booked'  
  ),
  
--this is to get all the hotelnet inquries
 hotelnet_booking AS 
 (
  SELECT DISTINCT
  ota.inquiry_id
  FROM {{ source('flatbook','ota_reservations')}} ota
  WHERE lower(channel_booking_details:channel) = 'hotelnet'
 ),
 
--this is to get agency ID
 iata_number AS
 (SELECT DISTINCT
  ota.inquiry_id
  ,value:Reference::string AS agency_id
  FROM {{ source('flatbook','ota_reservations')}} ota
  ,lateral flatten( input => channel_booking_Details:external_references)
  WHERE value:Type::string = 'IATA'
 ),

--this is to get booking ID
booking_id as
 (SELECT DISTINCT
  ota.inquiry_id
  ,value:Reference::string AS  booking_id
   FROM {{ source('flatbook','ota_reservations')}} ota
  , lateral flatten( input => channel_booking_Details:external_references)
  where value:Type::string = 'CRS'
 ),
 
--get the inquiry payment status for commission payment state
 invoice_state AS
 ( SELECT DISTINCT r.inquiry_id
  , r.invoice_state
  FROM {{ source('core_data_models','fact_revenue' )}} r
  JOIN inquiry_details f ON f.inquiry_id = r.inquiry_id
 ),
 
 booking_source as 
 (SELECT DISTINCT 
  b.code_value
  ,b.code_desc
  from {{ source('utils','onyx_codes')}} b
  where code_type = 'BOOKINGSOURCE'
 )

SELECT DISTINCT 
 'PR' as record_type
,'02' as payment_record_type
,'A' as action_code
,COALESCE(LPAD(f.parent_inquiry_id,12,0),'000000000000') as payment_record_number 
,'SO' as brand_code
,lpad(f.unit_id,10,0) as property_id
--,b.code_value as booking_source --uncomment once we have value 
,'XXX' as booking_source 
,COALESCE(left(bi.booking_id,12),'000000000000')  as primary_confirmation_number --need to check for GDS booking_ids
,NULL as secondary_confirmation_number 
,NULL as cancellation_number 
,NULL as cancellation_origination_code
,NULL as corporate_id_number
,COALESCE(ota.agency_id,'11111111') as agency_id 
,COALESCE(split_part(i.name,' ',-1),'  ') as guest_last_name
--,split_part(i.name,' ',1) as guest_first_name
,NULL as guest_first_name
,NULL as PNR_number
,NULL as GNR_number
,NULL as GNR_sequence
,'01' as record_status_code --based on status of payment for now all paid
,'XXXXXX' as record_reason_code
,COALESCE(f.check_in_dt,'99999999') as arrival_date
,COALESCE(f.check_out_dt,'99999999') as departure_date
,COALESCE(f.booked_at,'99999999') as booking_date
,NULL as room_type
,COALESCE(f.length_of_stay,1) as number_of_nights
,1 as number_of_rooms
,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local,'S000000000000.00'),'.',''),'+',0),'000000000000000') as total_revenue
,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local,'S000000000000.00'),'.',''),'+',0),'000000000000000') as gross_commission_due --get commission percentage
,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local,'S000000000000.00'),'.',''),'+',0),'000000000000000')  as adjustment_amount --only not equal to 0 for updates in case wrong amount was send
,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local,'S000000000000.00'),'.',''),'+',0),'000000000000000') as net_commission_due --logic based on adjustment amount else same as gross amount
,'000000' as commission_percentage
--,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local,'S000.00'),'.',''),'+',0),'000000') as commission_percentage
,COALESCE(REPLACE(REPLACE(to_varchar(f.room_local,'S000000000000.00'),'.',''),'+',0),'000000000000000') as commission_flat_amount
,COALESCE(f.currency_code,'USD') as transaction_currency_code
,000 as total_tax_records
,000000000000000 as total_tax_amount
,NULL as  rate_plan_code
,NULL as  promotion_code
,'||' as  record_end
,to_date('{{ var("run_date") }}','YYYYMMDD') as snapshot_date
FROM inquiry_details f
LEFT JOIN hotelnet_booking hnb on hnb.inquiry_id = f.parent_inquiry_id --change this to inner join
LEFT JOIN {{ source('flatbook','inquiries' )}} i on f.inquiry_id = i.id
LEFT JOIN iata_number ota on f.parent_inquiry_id = ota.inquiry_id 
LEFT JOIN booking_id bi on f.parent_inquiry_id = bi.inquiry_id
LEFT JOIN booking_source b on i.website = b.code_desc
