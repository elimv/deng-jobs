{{
    config(
        materialized="table",
        schema = "staging"
    )
}}



with stage_prediction_calculation as (
    select 
 s.*,
Case when Triage_idle_started_at is not null then Triage_idle_started_at
      when DATEADD(DAY,-a.lead_time,u.availability_start_date)  < current_date() then current_date()+7
      else DATEADD(DAY,-a.lead_time,u.availability_start_date::date)
      end as predicted_triage_request,
Case when Triage_idle_started_at is not null then 'Triage Requested'
else 'Triage not Requested'
end as triage_request_status
,Case when u.bookable_at <= current_date then  GREATEST(datediff('day',availability_start_date,bookable_at),0) 
else null end as Actual_Burn_days
,Case  when Move_In_active_started_at::date is not null then Move_In_active_started_at::date
      when Ordering_idle_started_at::date is not null and Ordering_idle_started_at::date + a.shipping < current_date then current_date+7
      when Ordering_idle_started_at::date is not null and Ordering_idle_started_at::date + a.shipping >= current_date then Ordering_idle_started_at::date + a.shipping
      when predicted_triage_request::date + a.OT_prior_to_move_in < current_date then current_date+7
      else predicted_triage_request::date + a.OT_prior_to_move_in
      end as predicted_move_in_date_stage
,Case when u.availability_start_date::date <= u.bookable_at::date then u.bookable_at::date
      when u.availability_start_date::date > u.bookable_at::date then u.availability_start_date::date
      when predicted_move_in_date_stage::date + a.OT_after_move_in < u.availability_start_date::date then u.availability_start_date::date
      else predicted_move_in_date_stage::date + a.OT_after_move_in
      end as predicted_guest_bookable_date_stage
,Case when Override_MOVE_IN_DATE is not null and MOVE_IN_ACTIVE_STARTED_AT is null then Override_MOVE_IN_DATE
      else COALESCE(Override_MOVE_IN_ACCESS_DATE,MOVE_IN_ACTIVE_STARTED_AT) end as predicted_move_in_date
-- ,case when Override_MOVE_IN_ACCESS_DATE is not null 
,datediff(days,Coalesce(Override_MOVE_IN_ACCESS_DATE,MOVE_IN_ACTIVE_STARTED_AT),COALESCE(Override_GUEST_READY_DATE,u.final_guest_ready_date) ) as PREDICTED_GUEST_READY_TIME
      from {{ref('dim_onboarding')}} u
      join  dashboards.onboarding_assumptions a on (a.project_size = u.project_size_group) and date_trunc('quarter', a.quarter)= '2020-04-01'
      left join {{ref('fact_onboarding_timestamp_actual')}} s on s.flatbook_id = u.flatbook_id and s.FLATBOOK_TABLE = u.FLATBOOK_TABLE
)


select distinct u.onboarding_id,u.ONBOARDING_REF,u.FLATBOOK_ID,u.FLATBOOK_TABLE,u.building_id,u.deal_id

---Predicted dates
,Coalesce(Override_availability_start_date,availability_start_date) as Predicted_availability_start_date
,coalesce(Override_MOVE_IN_DATE,predicted_move_in_date_stage) as ADJUSTMENT_MOVE_IN
, case when  Actual_Burn_days is null and  Override_guest_bookable_date < CURRENT_DATE then CURRENT_DATE + 3 
    when Actual_Burn_days is null and  greatest(Predicted_availability_start_date,Override_guest_bookable_date) is not null then greatest(Predicted_availability_start_date,Override_guest_bookable_date)
    when  Override_availability_start_date is not null and Override_guest_bookable_date < Override_availability_start_date then Predicted_availability_start_date 
    when  Override_guest_bookable_date is NOT null and Actual_Burn_days is null then Override_guest_bookable_date 
    when u.BOOKABLE_AT is null and predicted_guest_bookable_date_stage< getdate() then CURRENT_DATE + 3
    when predicted_guest_bookable_date_stage < Predicted_availability_start_date then Predicted_availability_start_date 
    else predicted_guest_bookable_date_stage END as PREDICTED_GUEST_BOOKABLE_DATE
    ,predicted_move_in_date

---metrics
,Actual_Burn_days
,(u.availability_start_date - u.sign_date::date) as Actual_Signed_Lead_Time
,(u.availability_start_date - Triage_idle_started_at::date) as Actual_Onboarding_Lead_Time
,case when  Actual_Burn_days is not null and  (availability_start_date !=override_availability_start_date) and datediff(days, to_date(Predicted_availability_start_date),u.BOOKABLE_AT) <0 then 0 
when Actual_Burn_days is not null and (availability_start_date!=override_availability_start_date) then datediff(days, to_date(Predicted_availability_start_date),u.BOOKABLE_AT)
when Actual_Burn_days is not null then Actual_Burn_days
when  Predicted_availability_start_date > PREDICTED_GUEST_BOOKABLE_DATE then 0
else datediff(days , Predicted_availability_start_date,PREDICTED_GUEST_BOOKABLE_DATE) end as Predicted_BURN_DAYS
,PREDICTED_GUEST_READY_TIME
---status
,case when  PREDICTED_GUEST_BOOKABLE_DATE > CURRENT_DATE and Predicted_availability_start_date <= CURRENT_DATE THEN 'Behind' 
when PREDICTED_GUEST_BOOKABLE_DATE  > Predicted_availability_start_date and Predicted_availability_start_date > CURRENT_DATE then 'At Risk' 
when  PREDICTED_GUEST_BOOKABLE_DATE <= CURRENT_DATE then 'Complete' ELSE 'On Track' END as Progress_Status	
,Case when Ordering_idle_started_at is null then 'Not Complete' else 'Complete' end as Design_status
,Case when u.bookable_at <= current_date and availability_start_date <=current_date then 'Live'
      when u.life_status = 'complete' then 'Guest Ready'
      when u.life_status = 'on_boarding' then 'Onboarding'
      when u.life_status = 'signed' then 'Signed'
      else u.life_status end as Onboarding_Status

from {{ref('dim_onboarding')}} u
left join  stage_prediction_calculation spc on spc.onboarding_id = u.onboarding_id

