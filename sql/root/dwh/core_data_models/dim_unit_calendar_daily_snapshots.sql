{{
    config(
        materialized='incremental'
    )
}}

WITH 
dead_units as (
    select 
        a.auditable_id 
        ,max(a.created_at::date) as dead_date
    from {{source('flatbook','audits')}} a
    left join {{ref('dim_unit')}} u on u.id = a.auditable_id
      where a.auditable_type = 'Unit' and a.audited_changes like '%%dead%%'
      and u.life_status = 'dead'
    group by 1),

reservations as (
    SELECT
      inquiry_id
    , unit_id
    , inquiry_type
    , table_source
    , state_derived
    , check_in_dt
    , check_out_dt
    , length_of_stay
    , row_number() over (partition by inquiry_id, table_source order by updated_at desc) as row_num
    FROM {{ref('fact_inquiry')}}), 

internal_holds as (
    SELECT
     ih.id
    ,'internal_hold'::varchar as status
    , ih.unit_id
    , to_date(convert_timezone(u.timezone,'UTC',start_at::timestamp_ntz)) as start_date
    , to_date(convert_timezone(u.timezone,'UTC',end_at::timestamp_ntz)) as end_date
    , iht.name
    ,ih.state
    , row_number() over (partition by ih.unit_id, concat(to_date(ih.start_at),to_date(ih.end_at)), ih.state order by ih.updated_at::timestamp_ntz desc) as row_num
    FROM {{source('flatbook','internal_holds')}} ih
      LEFT JOIN {{source('flatbook','internal_hold_types')}}  iht on iht.id = ih.internal_hold_type_id
      LEFT JOIN {{ref('dim_unit')}} u on u.id = ih.unit_id
   
  ),

base_calendar as (
SELECT DISTINCT
    CONCAT(u.id,d.date) as primary_key
  , d.date
  , u.id as unit_id
  , COALESCE (
        CASE
      WHEN (r.state_derived = 'booked' AND (d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') in ('GuestInquiry','') THEN 'booked' 
      WHEN (r.state_derived = 'booked' AND (d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') in ('corporate','student','residence') THEN 'booked' 
      WHEN (r.state_derived = 'booked' AND (d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') = 'PartnerInquiry' THEN 'Partner'
      WHEN (r.state_derived = 'booked' AND (d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') = 'EmployeeInquiry' THEN 'Employee' 
      WHEN (r.state_derived = 'booked' AND (d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') = 'CorporateInquiry' THEN 'booked' 
      WHEN d.date < least(u.bookable_date,u.availability_start_date, r.check_in_dt) and ih.status is null then 'not available' 
      WHEN d.date > greatest(u.dead_date, r.check_out_dt) and ih.status is null then 'not available' END
      , CASE when ih.state = 'live' then ih.status else null end
      , 'available'
    ) as date_status
  , COALESCE (
      CASE WHEN ((d.date >= r.check_in_dt) AND (d.date < r.check_out_dt) AND r.state_derived = 'booked') THEN r.inquiry_id END
    , CASE WHEN ih.state = 'live' THEN ih.id ELSE 0 END) as date_status_id
  , COALESCE(case when r.state_derived = 'booked' then r.inquiry_type else null end, 'Not Applicable') as inquiry_type
  , COALESCE(
    CASE WHEN r.state_derived = 'booked' and r.length_of_stay < 7 then 'less than 7 days'
         WHEN r.state_derived = 'booked' and r.length_of_stay >= 7 and r.length_of_stay < 14 then '7 or more and less than 14 days' 
         WHEN r.state_derived = 'booked' and r.length_of_stay >= 14 and r.length_of_stay < 30 then '14 or more and less than 30'
         WHEN r.state_derived = 'booked' and r.length_of_stay >= 30 then '30 or more' END
    ,'no stay') as length_of_stay
  , COALESCE (case when r.state_derived = 'booked' then r.table_source else null end, 
              case when ih.state='live' then ih.status else null end,
              'Not Applicable') as table_source
  , u.corporate_sales_booking

FROM {{ref('dim_date')}} d
JOIN (select distinct u.*, du.auditable_id, du.dead_date, row_number() over (partition by u.id order by u.updated_at desc) as row_num from {{ref('dim_unit_snapshots')}} u 
  LEFT JOIN dead_units du on du.auditable_id = u.id) u on d.date between '2013-01-01' and coalesce(dateadd('year',2,u.dead_date), dateadd('year',2,current_date()))
  LEFT JOIN reservations r on r.unit_id = u.id and (d.date >= r.check_in_dt) AND (d.date < r.check_out_dt) and r.row_num = 1
  LEFT JOIN internal_holds ih on ih.unit_id = u.id and (d.date >= ih.start_date) AND (d.date <= (ih.end_date - 1)) AND ih.row_num = 1
  {% if is_incremental() %}
  WHERE u.row_num = 1 and r.row_num = 1 and ih.row_num = 1
{% endif %})

SELECT
primary_key
,date
,unit_id
,date_status
,CASE WHEN corporate_sales_booking = FALSE and coalesce(inquiry_type,'') not in ('corporate','student','residence','CorporateInquiry') and date_status= 'booked' then 'st_booked'
      WHEN corporate_sales_booking = TRUE and date_status= 'booked' then 'lt_booked'
      WHEN corporate_sales_booking = FALSE and coalesce(inquiry_type,'') in ('corporate','student','residence','CorporateInquiry') and date_status= 'booked' then 'lt_booked'
      WHEN corporate_sales_booking = FALSE and coalesce(inquiry_type,'') not in ('corporate','student','residence','CorporateInquiry') and date_status= 'available' then 'st_available'
      WHEN corporate_sales_booking = TRUE and date_status= 'available' then 'lt_available'
      WHEN corporate_sales_booking = FALSE and coalesce(inquiry_type,'') in ('corporate','student','residence','CorporateInquiry') and date_status= 'available' then 'lt_available'
      ELSE date_status END as date_status_derived
,max(date_status_id) as date_status_id
,inquiry_type
,length_of_stay
,table_source
,corporate_sales_booking     
,count(CASE WHEN (date_status not in ('internal_hold','not available')) AND (corporate_sales_booking = FALSE) AND coalesce(inquiry_type,'') not in ('corporate','student','residence','CorporateInquiry') THEN date END) over (partition by unit_id order by date) as days_on_str
FROM base_calendar
GROUP BY 1,2,3,4,5,7,8,9,10


