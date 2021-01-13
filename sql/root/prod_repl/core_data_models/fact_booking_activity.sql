{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH bm_ext as
(
SELECT *,row_number() over (partition by source_inquiry_id order by created_at desc) as last_seq
FROM {{source('flatbook','booking_modifications')}}
WHERE type in ('Booking::Modifications::Extension','Booking::Modifications::Reduction')
--and _fivetran_deleted = FALSE
),

extensions as
(
SELECT
      i.inquiry_id
    , i.check_in_dt::date as checkin_dt
    , i.check_out_dt::date as checkout_dt
    , l.original_checkin::date as original_checkin_dt
    , l.original_checkout::date as original_checkout_dt
    , l.new_checkin::date as new_checkin
    , l.new_checkout::date as new_checkout
    , i.city
    , i.timezone
    , l.last_seq
    , l.created_at
FROM bm_ext l
LEFT JOIN {{ref('fact_inquiry_stage')}} i ON i.inquiry_id = l.source_inquiry_id and i.table_source = 'inquiries'
WHERE l.last_seq = 1 and lower(i.state_derived) = 'booked' and l.new_checkin is not null and l.new_checkout is not null
),

inquiries as
(
SELECT
  inquiry_id,
  inquiry_dt,
  created_at,
  unit_id,
  city_id,
  check_in_dt::date as check_in_dt,
  check_out_dt::date as check_out_dt,
  length_of_stay,
  booked_at,
  updated_at,
  cancelled_date,
  state,
  state_derived,
  table_source
FROM {{ref('fact_inquiry_stage')}}
WHERE 1=1
    and booked_at is not null
    and unit_id is not null
),

ia_rev_extract as
(
SELECT
 ia.parent_inquiry_id,
 ia.parent_inquiry_booked_at,
 ia.parent_inquiry_check_in_dt as parent_inquiry_checkin_dt,
 ia.parent_inquiry_check_out_dt as parent_inquiry_checkout_dt,
 ia.inquiry_id,
 ia.table_source,
 ia.currency_code,
 ia.booked_at,
 min(ia.booked_at) over (partition by ia.parent_inquiry_id, ia.table_source order by ia.inquiry_level asc, ia.event_timestamp asc) as min_booked_at,
 ia.check_in_dt as checkin_dt,
 ia.check_out_dt as checkout_dt,
 coalesce(e.new_checkin, iq.check_in_dt, ia.final_check_in_dt::date)::date as final_checkin_dt,
 coalesce(e.new_checkout, iq.check_out_dt, ia.final_check_out_dt::date)::date as final_checkout_dt,
 ia.final_booked_at,
 ia.inquiry_level,
 ia.total_local,
 ia.base_local_adj,
 ia.state,
 ia.event_detail,
 ia.event_timestamp as updated_at,

 datediff(day, final_checkin_dt, final_checkout_dt) as booked_days,

 i.cancelled_date,
 (max(i.cancelled_date) over (partition by ia.parent_inquiry_id, ia.table_source order by ia.inquiry_level asc, ia.event_timestamp asc))::date as max_cancelled_dt,
 i.unit_id as inq_unit_id,
 i.city_id as inq_city_id,
 i.city as inq_city,
 i.payment_plan_present as inq_payment_plan_present,
 i.length_of_stay,
 i.days_before_arrival,
 i.lts_no_shuffling,
 i.timezone,

 r.bill_date,
 r.line_item_id,
 r.item_type,
 r.invoice_type,
 r.refund_state,
 r.charge_local,

 r.payment_plan_present as payment_plan_present,
 r.booked_at as f_rev_booked_at,
 r.currency_code as f_rev_currency_code,

 case when r.bill_date is null then 'NO' else 'YES' end as f_rev_entry,
 case when f_rev_entry = 'YES' then r.unit_id else NULL end as f_rev_unit_id,

 case when r.bill_date::date < min_booked_at::date then 'BEFORE_BOOKED'
      when r.bill_date::date > min_booked_at::date then 'AFTER_BOOKED'
      when r.bill_date::date = min_booked_at::date then 'ON_BOOKED_DT' else 'N/A' end as booked_flag,

 case when r.bill_date::date < final_checkin_dt::date then 'PRE_STAY'
      when r.bill_date::date >= final_checkin_dt::date and r.bill_date <= final_checkout_dt::date then 'DURING_STAY'
      when r.bill_date::date > final_checkout_dt::date then 'POST_STAY' else 'N/A' end as stay_flag,

 case when i.cancelled_date is null then 'ACTIVE' else 'CANCEL' end as active_or_cancel,

 case when i.cancelled_date is null then 'N'
      when i.cancelled_date is not null and i.cancelled_date::date = max_cancelled_dt::date then 'Y' else 'N' end as is_cancelled,

 case when r.unit_id <> iq.unit_id then 'Y' else 'N' end as is_relocation,

 case when coalesce(final_checkin_dt, iq.check_in_dt) <> ia.parent_inquiry_check_in_dt::date or coalesce(final_checkout_dt, iq.check_out_dt) <> ia.parent_inquiry_check_out_dt::date then 'Y'
      else 'N' end as is_extension,

 case when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and ia.booked_at is not null and ia.booked_at = ia.parent_inquiry_booked_at and ia.parent_inquiry_booked_at::date = r.bill_date::date and f_rev_entry = 'YES' and i.unit_id = r.unit_id then 'N'
      else 'Y' end as is_modified,

 case when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and ia.booked_at is not null and ia.booked_at = ia.parent_inquiry_booked_at and f_rev_entry = 'YES' and i.unit_id = r.unit_id then 'INITIAL_BOOKING'
      when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and ia.booked_at is null then 'INITIAL_INQ_NO_BOOKING'
      when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and f_rev_entry = 'NO' then 'INITIAL_INQ_NO_REVENUE'
      when ia.inquiry_id = e.inquiry_id and final_checkin_dt = e.new_checkin and final_checkout_dt = e.new_checkout and f_rev_entry = 'YES' and i.unit_id = r.unit_id then 'SAME_INQ-UNIT_EXT'
      when ia.inquiry_id = e.inquiry_id and final_checkin_dt = e.new_checkin and final_checkout_dt = e.new_checkout and f_rev_entry = 'YES' and i.unit_id != r.unit_id then 'SAME_INQ-DIFF_UNIT_EXT'
      when ia.inquiry_id = e.inquiry_id and final_checkin_dt = e.new_checkin and final_checkout_dt = e.new_checkout and f_rev_entry = 'NO' then 'SAME_INQ_EXT'
      when ia.inquiry_level != 1 and (checkin_dt::date <> final_checkin_dt::date or checkout_dt::date <> final_checkout_dt::date) and f_rev_entry = 'YES' and r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id, ia.table_source order by ia.inquiry_level asc, ia.event_timestamp asc),0) then 'EXTN_AND_RELO'
      when ia.inquiry_level != 1 and (checkin_dt::date <> final_checkin_dt::date or checkout_dt::date <> final_checkout_dt::date) then 'EXTENSION'
      when ia.inquiry_level != 1 and (checkin_dt::date = final_checkin_dt::date) and (checkout_dt::date = final_checkout_dt::date) and f_rev_entry = 'YES' and r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id, ia.table_source order by ia.inquiry_level asc, ia.event_timestamp asc),0) then 'RELOCATION' --for inquiries rolling upto a parent inquiry, unit is assigned and it had a diff value prior
      when ia.inquiry_level != 1 and f_rev_entry = 'YES' and (r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id, ia.table_source order by ia.inquiry_level asc, ia.event_timestamp asc),0)) and (nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id, ia.table_source order by ia.inquiry_level asc, ia.event_timestamp asc),0) = 0) then 'UNIT_ALLOCATE' --prior unit NULL, now has value
      else 'MODIFICATION' end as event_flag,
    --TO-DO: all unmapped in MODIFICATION flag

 booked_flag||' : '||stay_flag||' : '||active_or_cancel||' : '||event_flag as inquiry_flag

FROM {{ref('fact_inquiry_adjustment')}} ia
LEFT JOIN
    (
      SELECT
        bill_date,
        line_item_id,
        item_type,
        guest_account_id,
        unit_id,
        booked_at,
        currency_code,
        inquiry_id,
        invoice_id,
        invoice_state,
        invoice_type,
        table_source,
        refund_state,
        charge_local,
        payment_local,
        created_at,
        updated_at,
        payment_plan_present
      FROM {{ref('fact_revenue')}}
    ) r ON ia.inquiry_id = r.inquiry_id and ia.table_source = r.table_source
LEFT JOIN {{ref('fact_inquiry_stage')}} i ON ia.inquiry_id = i.inquiry_id and ia.table_source = i.table_source
LEFT JOIN extensions e ON ia.inquiry_id = e.inquiry_id
LEFT JOIN inquiries iq ON ia.parent_inquiry_id = iq.inquiry_id and ia.table_source = iq.table_source
)

SELECT * FROM ia_rev_extract
--  ORDER BY parent_inquiry_id desc, inquiry_level asc, bill_date asc