{{
    config(
        materialized='incremental',
        unique_key='primary_key' 
    )
}}

WITH 
dead_units as (
    select 
        a.auditable_id 
        ,max(a.created_at::date) as dead_date
    from {{source('flatbook','audits')}} a
    left join {{ref('dim_unit_current')}} u on u.id = a.auditable_id
      where a.auditable_type = 'Unit' and a.audited_changes like '%%dead%%'
      and u.life_status = 'dead'
    group by 1),

reservations as (
    SELECT
      inquiry_id
    , unit_id
    , inquiry_type
    , table_source
    , inquiry_status
    , checkin_date
    , checkout_date
    , row_number() over (partition by inquiry_id, table_source order by updated_timestamp desc) as row_num
    FROM {{ref('fact_inquiry_reservations')}}
    WHERE inquiry_id <>677272), -- This is a duplicate inquiry from an issue with Homeaway.  Best way to maintain unique contraint of primary key is to remove it. 

internal_holds as (
    SELECT
     ih.id
    ,'internal_hold'::varchar as status
    , ih.unit_id
    , to_date(convert_timezone(u.timezone,'UTC',start_at::timestamp_ntz)) as start_date
    , to_date(convert_timezone(u.timezone,'UTC',end_at::timestamp_ntz)) as end_date
    , iht.name
    ,ih.state
    , row_number() over (partition by ih.unit_id, ih.created_at order by ih.updated_at::timestamp_ntz desc) as row_num
    FROM {{source('flatbook','internal_holds')}} ih
      LEFT JOIN {{source('flatbook','internal_hold_types')}}  iht on iht.id = ih.internal_hold_type_id
      LEFT JOIN {{ref('dim_unit_current')}} u on u.id = ih.unit_id
   
  )

SELECT DISTINCT
    concat(d.date, u.id,COALESCE (CASE WHEN ((d.date >= r.checkin_date) AND (d.date < r.checkout_date)) THEN r.inquiry_id END, ih.id,0)) as primary_key
  , d.date
  , u.id as unit_id
  , u.rental_type
  , COALESCE (r.table_source,ih.status,'Not Applicable') as status_source
  , COALESCE (
        CASE
      WHEN ((d.date >= r.checkin_date) AND (d.date < r.checkout_date)) and r.inquiry_type = 'STR' THEN 'booked' 
      WHEN ((d.date >= r.checkin_date) AND (d.date < r.checkout_date)) and r.inquiry_type = 'LTR' THEN 'booked' 
      WHEN ((d.date >= r.checkin_date) AND (d.date < r.checkout_date)) and r.inquiry_type = 'partner_inquiry' THEN 'partner_booked'
      WHEN ((d.date >= r.checkin_date) AND (d.date < r.checkout_date)) and r.inquiry_type = 'employee_inquiry' THEN 'employee_booked' END
      , ih.status
      , 'available'
    ) as status
  , COALESCE (
      CASE WHEN ((d.date >= r.checkin_date) AND (d.date < r.checkout_date)) THEN r.inquiry_id END
    , ih.id
    ,0) status_id

FROM {{ref('dim_date')}} d
JOIN (select distinct u.*, du.auditable_id, du.dead_date, row_number() over (partition by u.id order by u.updated_timestamp desc) as row_num from {{ref('dim_unit_current')}} u 
  LEFT JOIN dead_units du on du.auditable_id = u.id) u on d.date between coalesce(u.bookable_date,u.availability_start_date) and coalesce(u.dead_date, u.availability_end_date, dateadd('year',2,current_date()))
  LEFT JOIN reservations r on r.unit_id = u.id and (d.date >= r.checkin_date) AND (d.date < r.checkout_date) and r.row_num = 1 and r.inquiry_status in ('completed', 'booked', 'rented')
  LEFT JOIN internal_holds ih on ih.unit_id = u.id and (d.date >= ih.start_date) AND (d.date <= (ih.end_date - 1)) AND ih.row_num = 1 AND ih.state = 'live'

{% if is_incremental() %}
  WHERE u.row_num = 1 and r.row_num = 1 and ih.row_num = 1
{% endif %}