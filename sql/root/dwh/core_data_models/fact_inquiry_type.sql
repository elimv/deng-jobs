{{
    config(
        materialized="table",
        schema="staging",
        post_hook=["alter table {{this}} swap with core_data_models.{{this.table}}"]
    )
}}

WITH ia_rev_extract as
(
SELECT
 ia.parent_inquiry_id,
 ia.parent_inquiry_booked_at,
 ia.parent_inquiry_check_in_dt,
 ia.parent_inquiry_check_out_dt,
 ia.inquiry_id,
 ia.table_source,
 ia.currency_code,
 ia.booked_at,
 ia.check_in_dt,
 ia.check_out_dt,
 ia.final_check_in_dt,
 ia.final_check_out_dt,
 ia.final_booked_at,
 ia.inquiry_level,
 ia.total_local,
 ia.total_local_adj,
 ia.state,
 ia.event_detail,
 ia.event_timestamp,
 i.cancelled_date,
 r.bill_date,
 r.invoice_type,
 r.refund_state,
 r.charge_local,
 case when r.bill_date is null then 'NO' else 'YES' end as rev_entry,
 r.booked_at as rev_booked_at,
 case when rev_entry = 'YES' then r.unit_id else NULL end as unit_id,
 case when r.bill_date::date < ia.booked_at::date then 'BEFORE_BOOKED'
      when r.bill_date::date > ia.booked_at::date then 'AFTER_BOOKED'
      when r.bill_date::date = ia.booked_at::date then 'ON_BOOKED_DT' else 'N/A' end as booked_flag,
 case when r.bill_date::date < ia.final_check_in_dt::date then 'PRE_STAY'
      when r.bill_date::date >= ia.final_check_in_dt::date and r.bill_date <= ia.final_check_out_dt::date then 'DURING_STAY'
      when r.bill_date::date > ia.final_check_out_dt::date then 'POST_STAY' else 'N/A' end as stay_flag,
 case when i.cancelled_date is null then 'ACTIVE' else 'CANCEL' end as active_or_cancel,
 case when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and ia.booked_at is not null and ia.booked_at = ia.parent_inquiry_booked_at then 'INITIAL_BOOKING'
      when ia.inquiry_level = 1 and ia.parent_inquiry_id = ia.inquiry_id and ia.booked_at is null then 'INITIAL_INQ_NO_BOOKING'
      when ia.inquiry_level !=1 and (ia.check_in_dt::date <> ia.final_check_in_dt::date or ia.check_out_dt::date <> ia.final_check_out_dt::date) and rev_entry = 'YES' and r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0) then 'EXTN_AND_RELO'
      when ia.inquiry_level !=1 and (ia.check_in_dt::date <> ia.final_check_in_dt::date or ia.check_out_dt::date <> ia.final_check_out_dt::date) then 'EXTENSION'
      when ia.inquiry_level !=1 and (ia.check_in_dt::date = ia.final_check_in_dt::date) and (ia.check_out_dt::date = ia.final_check_out_dt::date) and rev_entry = 'YES' and r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0) then 'RELOCATION' --for inquiries rolling upto a parent inquiry, unit is assigned and it had a diff value prior
      when ia.inquiry_level !=1 and rev_entry = 'YES' and (r.unit_id != nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0)) and (nvl(lag(r.unit_id,1,0) over (partition by ia.parent_inquiry_id order by ia.inquiry_level asc, ia.event_timestamp asc),0) = 0) then 'UNIT_ALLOCATE' --prior unit NULL, now has value
      else 'MODIFICATION' end as event_flag, --TO-DO: all unmapped in MODIFICATION flag
 booked_flag||' : '||stay_flag||' : '||active_or_cancel||' : '||event_flag as inquiry_flag
FROM {{ref('fact_inquiry_adjustment')}} ia
LEFT JOIN
    (
      SELECT booked_at, bill_date, unit_id, inquiry_id, refund_state, invoice_type, table_source, sum(charge_local) as charge_local
      FROM {{ref('fact_revenue')}}
      GROUP BY 1, 2, 3, 4, 5, 6, 7
    ) r ON ia.inquiry_id = r.inquiry_id and ia.table_source = r.table_source
LEFT JOIN {{ref('fact_inquiry')}} i ON ia.inquiry_id = i.inquiry_id and ia.table_source = i.table_source
)

select * from ia_rev_extract
--where parent_inquiry_id in (781233, 857577)