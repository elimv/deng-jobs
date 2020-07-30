{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


WITH bm_ext as
(
SELECT *,row_number() over (partition by source_inquiry_id order by created_at desc) as last_seq
FROM prod_repl.flatbook_public.booking_modifications
WHERE type = 'Booking::Modifications::Extension' and _fivetran_deleted = FALSE
),

extensions as
(
SELECT
i.inquiry_id
, convert_timezone(i.timezone, 'UTC', i.check_in_dt) as checkin_dt
, convert_timezone(i.timezone, 'UTC', i.check_out_dt) as checkout_dt
, l.new_checkin
, l.new_checkout
--, checkin_dt = l.new_checkin as ben_checkin
--, checkout_dt = l.new_checkout as ben_checkout
, i.city
, i.timezone
, l.last_seq
, l.created_at
FROM bm_ext l
LEFT JOIN prod_repl.core_data_models.fact_inquiry i on i.inquiry_id = l.source_inquiry_id and i.table_source = 'inquiries'
where last_seq = 1
and lower(i.state_derived) = 'booked'
),

ia_rev_extract as
(
SELECT
 ia.parent_inquiry_id,
 ia.parent_inquiry_booked_at,
 convert_timezone(i.timezone, 'UTC', ia.parent_inquiry_check_in_dt) as parent_inquiry_checkin_dt,
 convert_timezone(i.timezone, 'UTC', ia.parent_inquiry_check_out_dt) as parent_inquiry_checkout_dt,
 ia.inquiry_id,
 ia.table_source,
 ia.currency_code,
 ia.booked_at,
 case when convert_timezone(i.timezone, 'UTC', ia.check_in_dt) = e.checkin_dt then convert_timezone(i.timezone, 'UTC', ia.check_in_dt) else convert_timezone(i.timezone, 'UTC', ia.check_in_dt) end as checkin_dt,
 case when convert_timezone(i.timezone, 'UTC', ia.check_out_dt) = e.checkout_dt then convert_timezone(i.timezone, 'UTC', ia.check_out_dt) else convert_timezone(i.timezone, 'UTC', ia.check_out_dt) end as checkout_dt,
 convert_timezone(i.timezone, 'UTC', ia.final_check_in_dt) as final_checkin_dt,
 convert_timezone(i.timezone, 'UTC', ia.final_check_out_dt) as final_checkout_dt,
 ia.final_booked_at,
 ia.inquiry_level,
 ia.total_local,
 ia.total_local_adj,
 ia.state,
 ia.event_detail,
 ia.event_timestamp,
 i.cancelled_date,
 i.unit_id as inq_unit_id,
 i.city_id as inq_city_id,
 i.city as inq_city,
 i.timezone,
 r.bill_date,
 r.invoice_type,
 r.refund_state,
 r.charge_local,
 case when r.bill_date is null then 'NO' else 'YES' end as rev_entry,
 r.booked_at as rev_booked_at,
 r.currency_code as rev_currency_code,
 case when rev_entry = 'YES' then r.unit_id else NULL end as rev_unit_id,
 case when r.bill_date::date < ia.booked_at::date then 'BEFORE_BOOKED'
      when r.bill_date::date > ia.booked_at::date then 'AFTER_BOOKED'
      when r.bill_date::date = ia.booked_at::date then 'ON_BOOKED_DT' else 'N/A' end as booked_flag,
 case when r.bill_date::date < final_checkin_dt::date then 'PRE_STAY'
      when r.bill_date::date >= final_checkin_dt::date and r.bill_date <= final_checkout_dt::date then 'DURING_STAY'
      when r.bill_date::date > final_checkout_dt::date then 'POST_STAY' else 'N/A' end as stay_flag,
 case when i.cancelled_date is null then 'ACTIVE' else 'CANCEL' end as active_or_cancel,
 case when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and ia.booked_at is not null and ia.booked_at = ia.parent_inquiry_booked_at then 'INITIAL_BOOKING'
      when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and ia.booked_at is null then 'INITIAL_INQ_NO_BOOKING'
      when ia.inquiry_id = e.inquiry_id and ia.final_check_in_dt = e.new_checkin and ia.final_check_out_dt = e.new_checkout then 'SAME_INQ_EXT'
      when ia.inquiry_level != 1 and (checkin_dt::date <> final_checkin_dt::date or checkout_dt::date <> final_checkout_dt::date) and rev_entry = 'YES' and r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0) then 'EXTN_AND_RELO'
      when ia.inquiry_level != 1 and (checkin_dt::date <> final_checkin_dt::date or checkout_dt::date <> final_checkout_dt::date) then 'EXTENSION'
      when ia.inquiry_level != 1 and (checkin_dt::date = final_checkin_dt::date) and (checkout_dt::date = final_checkout_dt::date) and rev_entry = 'YES' and r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0) then 'RELOCATION' --for inquiries rolling upto a parent inquiry, unit is assigned and it had a diff value prior
      when ia.inquiry_level != 1 and rev_entry = 'YES' and (r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0)) and (nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0) = 0) then 'UNIT_ALLOCATE' --prior unit NULL, now has value
      else 'MODIFICATION' end as event_flag, --TO-DO: all unmapped in MODIFICATION flag
 booked_flag||' : '||stay_flag||' : '||active_or_cancel||' : '||event_flag as inquiry_flag
FROM prod_repl.core_data_models.fact_inquiry_adjustment ia
LEFT JOIN
    (
      SELECT booked_at, bill_date, unit_id, inquiry_id, refund_state, invoice_type, table_source, currency_code, sum(charge_local) as charge_local
      FROM prod_repl.core_data_models.fact_revenue
      GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
    ) r ON ia.inquiry_id = r.inquiry_id and ia.table_source = r.table_source
LEFT JOIN prod_repl.core_data_models.fact_inquiry i ON ia.inquiry_id = i.inquiry_id and ia.table_source = i.table_source
LEFT JOIN extensions e ON ia.inquiry_id = e.inquiry_id
)

select * from ia_rev_extract
--where parent_inquiry_id in (781233, 857577)