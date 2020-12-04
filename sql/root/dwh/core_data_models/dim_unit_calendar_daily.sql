{{
    config(
        materialized="table",
        schema = "staging"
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

reservation_dates as (
    SELECT
      unit_id
    , min(check_in_dt) as min_checkin
    , max(check_out_dt) as max_checkout
    FROM {{ref('fact_inquiry_stage')}}
    WHERE state_derived='booked'
    GROUP BY 1),

inquiry_revenue as (
SELECT
    inquiry_id
    ,table_source
    ,payment_plan_present
    ,sum(case when item_type != 'Combined' and item_type not ilike '%tax%' and trim(lower(item_type)) not in ('vat','gst','city','exempt','county','state','hst','pst','channel commission','channel transaction fee (long term)', 'channel transaction fee','discount','member discount','price match','promotional discount','length of stay discount', 'hospitality discount') then charge_local else 0 end) as total_local
    ,sum(case when item_type = 'Combined' or item_type ilike '%tax%' or trim(lower(item_type)) in ('vat','gst','city','exempt','county','state','hst','pst') then charge_local else 0 end) as taxes_local
    ,sum(case when trim(lower(item_type)) in ('other fee','other','corporate','corporate lease revenue','outstanding bill','oustanding bill','student lease revenue','rent','base fee','lease inquiry','refund - offsetting revenue - leasing','others','credit card - chargebacks','relocation','eci/lco fee','voucher','short term', 'channel commission','channel transaction fee (long term)', 'channel transaction fee','discount','member discount','price match','promotional discount','length of stay discount', 'hospitality discount') then charge_local else 0 end) as base_local
    ,sum(case when trim(lower(item_type)) ilike ('%cleaning%') then charge_local else 0 end) as cleaning_local
    ,sum(case when (trim(lower(item_type)) in ('corporate housing - leasing - parking','corporate housing - leasing - pet fee','student leasing - partnership - incidental revenue','student leasing - leasing - pet fee','food and beverage','utilities','damage','parking','additional charge - damages - furniture & fixture','additional charge - shipping','additional charge - damages - unit','additional charge - damages - building','additional charge - lost keys','additional charge - towels/linens','corporate housing - partnership - parking revenue','student long term - leasing - incidental','corporate housing - leasing - incidental')
            or trim(lower(item_type)) like ('%additional charge%')) then charge_local else 0 end) as incidentals_local
    ,sum(case when trim(lower(item_type)) in ('channel commission','channel transaction fee (long term)', 'channel transaction fee') then charge_local*-1 else 0 end) as channel_commission_local
    ,sum(case when trim(lower(item_type)) in ('discount','member discount','price match','promotional discount','length of stay discount') then charge_local*-1 else 0 end) as discounts_local
    ,sum(case when trim(lower(item_type)) in ('hospitality discount') then charge_local*-1 else 0 end) as hospitality_discount_local
FROM {{ref('fact_revenue')}}
GROUP BY 1,2,3
),

reservations as (
    SELECT
      i.inquiry_id
    , i.unit_id
    , i.inquiry_type
    , i.table_source
    , i.state_derived
    , i.check_in_dt
    , i.check_out_dt
    , i.length_of_stay
    , ir.payment_plan_present
    , row_number() over (partition by i.inquiry_id, i.table_source order by i.updated_at desc) as row_num
    FROM {{ref('fact_inquiry_stage')}} i
    LEFT JOIN inquiry_revenue ir ON ir.inquiry_id = i.inquiry_id and ir.table_source = i.table_source
 ),

internal_holds as (
    SELECT
     ih.id
    ,'internal_hold'::varchar as status
    , ih.unit_id
    , convert_timezone('UTC',u.timezone,start_at::timestamp_ntz) as start_date
    , convert_timezone('UTC',u.timezone,end_at::timestamp_ntz) as end_date
    , iht.name
    ,ih.state
    , row_number() over (partition by ih.unit_id, concat(to_date(convert_timezone('UTC',u.timezone,start_at::timestamp_ntz)),to_date(convert_timezone('UTC',u.timezone,end_at::timestamp_ntz))), ih.state order by ih.updated_at::timestamp_ntz desc) as row_num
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
      WHEN ((d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') in ('GuestInquiry','') THEN 'booked'
      WHEN ((d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') in ('corporate','student','residence','CorporateInquiry') THEN 'booked'
      WHEN ((d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') = 'PartnerInquiry' THEN 'Partner'
      WHEN ((d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) and coalesce(r.inquiry_type,'') = 'EmployeeInquiry' THEN 'Employee'
      WHEN u.bookable_at is null and u.final_guest_ready_date is null and ih.status is null then 'not available'
      WHEN d.date < coalesce(convert_timezone('UTC',timezone, bookable_at::timestamp_ntz)::date, u.final_guest_ready_date) and ih.status is null then 'not available'
      WHEN d.date >= least(coalesce(u.availability_end_date,u.dead_date),
                             coalesce(u.dead_date,u.availability_end_date)) and ih.status is null then 'not available' END
      , ih.status
      , 'available'
    ) as date_status
  , COALESCE (
      CASE WHEN ((d.date >= r.check_in_dt) AND (d.date < r.check_out_dt)) THEN r.inquiry_id END
    , ih.id
    ,0) as date_status_id
  , COALESCE(r.inquiry_type, 'Not Applicable') as inquiry_type
  , COALESCE(
    CASE WHEN r.length_of_stay < 7 then 'less than 7 days'
         WHEN r.length_of_stay >= 7 and r.length_of_stay < 14 then '7 or more and less than 14 days'
         WHEN r.length_of_stay >= 14 and r.length_of_stay < 30 then '14 or more and less than 30'
         WHEN r.length_of_stay >= 30 then '30 or more' END
    ,'no stay') as length_of_stay
  , COALESCE (r.table_source,'Not Applicable') as table_source
  , u.corporate_sales_booking
  , r.payment_plan_present
FROM {{ref('dim_date')}} d
JOIN (select distinct u.*, du.auditable_id, du.dead_date,r.min_checkin,r.max_checkout, row_number() over (partition by u.id order by u.updated_at desc) as row_num from {{ref('dim_unit')}} u
  LEFT JOIN dead_units du on du.auditable_id = u.id
  LEFT JOIN reservation_dates r on u.id=r.unit_id) u on d.date between '2013-01-01' and coalesce(dateadd('month',30,u.dead_date),dateadd('year',2,current_date())) and u.row_num=1
  LEFT JOIN reservations r on r.unit_id = u.id and (d.date >= r.check_in_dt) AND (d.date < r.check_out_dt) and r.state_derived = 'booked' and r.row_num=1
  LEFT JOIN internal_holds ih on ih.unit_id = u.id and ((d.date >= to_date(ih.start_date) AND d.date <= (to_date(ih.end_date))-1) or (d.date = to_date(ih.end_date) and hour(ih.end_date) >= 16)) AND ih.row_num = 1 AND ih.state = 'live'),

status_derived as (
SELECT
primary_key
,date
,unit_id
,date_status
,CASE WHEN corporate_sales_booking = FALSE and coalesce(inquiry_type,'') not in ('corporate','student','residence','CorporateInquiry') and date_status= 'booked' then 'st_booked'
      WHEN (corporate_sales_booking = TRUE or payment_plan_present = TRUE) and date_status= 'booked' then 'lt_booked'
      WHEN ((corporate_sales_booking = FALSE and coalesce(inquiry_type,'') in ('corporate','student','residence','CorporateInquiry')) or payment_plan_present = TRUE) and date_status= 'booked' then 'lt_booked'
      WHEN corporate_sales_booking = FALSE and coalesce(inquiry_type,'') not in ('corporate','student','residence','CorporateInquiry') and date_status= 'available' then 'st_available'
      WHEN (corporate_sales_booking = TRUE or payment_plan_present = TRUE) and date_status= 'available' then 'lt_available'
      WHEN ((corporate_sales_booking = FALSE and coalesce(inquiry_type,'') in ('corporate','student','residence','CorporateInquiry')) or payment_plan_present = TRUE) and date_status= 'available' then 'lt_available'
      ELSE date_status END as date_status_derived
,max(date_status_id) as date_status_id
,inquiry_type
,max(length_of_stay) as length_of_stay
,table_source
,corporate_sales_booking
,payment_plan_present
FROM base_calendar
GROUP BY 1,2,3,4,5,7,9,10,11)

select
sd.*
,sum(CASE WHEN (date >= convert_timezone('UTC', timezone, bookable_at::timestamp_ntz)::date)
            AND (date_status_derived in ('st_booked','st_available')) THEN 1 else 0 END) over (partition by unit_id order by date) as days_on_str
from status_derived sd
left join {{ref('dim_unit')}} du on sd.unit_id=du.id
