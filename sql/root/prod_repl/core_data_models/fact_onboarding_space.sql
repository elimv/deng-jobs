{{
    config(
        materialized="table",
        schema = "staging"
    )
}}
with stage_actual_calculation as 
(
select distinct dsd.onboarding_id,flatbook_id,flatbook_table,current_step,

max(dsd.Confidence) as LC_DATE_STATUS
--Triage Step
, to_date(min(case when dsd.step = 'Triage' and dsd.state = 'idle' then dsd.started_at else null end)) as Triage_idle_started_at --Get triage request date
--Design Step
, to_date(max(case when dsd.step = 'Design' and dsd.state = 'Completed' then dsd.started_at else null end)) as Design_completed_at --Get Design completed date
--Ordering Step
, to_date(min(case when dsd.step = 'Ordering' and dsd.state = 'idle' then dsd.started_at else null end)) as Ordering_idle_started_at --Get Ordering request date
--Move In Step
, to_date(min(case when dsd.step = 'Move In' and dsd.state = 'started' then dsd.started_at else null end)) as Move_In_active_started_at --Get Move In start date
---Predicted dates
, to_date(max(case when dsd.step = 'LEASE_COMMENCEMENT' then dsd.started_at else null end)) as Override_availability_start_date
, to_date(max(case when dsd.step = 'MOVE_IN_ACCESS_DATE' then dsd.started_at else null end)) as Override_MOVE_IN_DATE
, to_date(max(case when dsd.step = 'FINAL_GUEST_READY' then dsd.started_at else null end)) as Override_GUEST_READY_DATE
, to_date(max(case when dsd.step = 'PREDICTED_GUEST_BOOKABLE' then dsd.started_at else null end)) as Override_guest_bookable_date
, to_date(max(case when dsd.step = 'MOVE_IN_DATE' then dsd.started_at else null end)) as Override_MOVE_IN_ACCESS_DATE
from  (select onboarding_id, last_value(step) over (partition by ONBOARDING_ID order by STARTED_AT) as current_step from 
       {{ref('fact_onboarding_timestamp_stage')}} where data_source not like 'SSOT-Gsheet') as ts 
       join {{ref('fact_onboarding_timestamp_stage')}} dsd on dsd.onboarding_id = ts.onboarding_id
   group by 1,2,3,4
),

stage_prediction_calculation as (
    select 
 s.*
 ,u.ONBOARDING_REF,u.building_id,u.BOOKABLE_AT,u.availability_start_date , u.sign_date, u.life_status,u.deal_id,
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
      ,COALESCE(Override_availability_start_date,availability_start_date ) as Override_availability_start_date_stage
,datediff(days,Coalesce(Override_MOVE_IN_ACCESS_DATE,MOVE_IN_ACTIVE_STARTED_AT),COALESCE(Override_GUEST_READY_DATE,u.final_guest_ready_date) ) as PREDICTED_GUEST_READY_TIME
,  case when Override_guest_bookable_date is null and u.PROPERTY_TYPE ilike '%Hospitality%' then 15
      when Override_guest_bookable_date is null and u.PROPERTY_TYPE ilike '%Multi-Family%' then 25
      else 0 end delay_burn_days
      from {{ref('dim_onboarding')}} u
      join  {{source('dashboards', 'onboarding_assumptions')}} a on (a.project_size = u.project_size_group) and date_trunc('quarter', a.quarter)= '2020-04-01'
      left join stage_actual_calculation s on s.flatbook_id = u.flatbook_id and s.FLATBOOK_TABLE = u.FLATBOOK_TABLE
),

onboaring_space as (
select distinct onboarding_id,ONBOARDING_REF,FLATBOOK_ID,FLATBOOK_TABLE,building_id,deal_id
--actual dates
,Move_In_active_started_at,Triage_idle_started_at,availability_start_date,bookable_at
---Predicted dates
,Coalesce(Override_availability_start_date,availability_start_date) as Predicted_availability_start_date
,case when (bookable_at <= current_date and availability_start_date <=current_date ) or life_status  ilike '%dead%' then  availability_start_date 
      when LC_DATE_STATUS = 'Final'  then Override_availability_start_date_stage
      when LC_DATE_STATUS = 'High Confidence' and DATEDIFF('days',date_trunc('month', current_date()),Override_availability_start_date_stage) < 90 then dateadd(day,30,Override_availability_start_date_stage)
      when LC_DATE_STATUS = 'High Confidence' and DATEDIFF('days',date_trunc('month', current_date()),Override_availability_start_date_stage) between 91 and 180 then dateadd(day,60,Override_availability_start_date_stage)
      when LC_DATE_STATUS = 'High Confidence' and DATEDIFF('days',date_trunc('month', current_date()),Override_availability_start_date_stage) > 180 then dateadd(day,60,Override_availability_start_date_stage)
      when (LC_DATE_STATUS = 'Low Confidence' or LC_DATE_STATUS is null) and DATEDIFF('days',date_trunc('month', current_date()),Override_availability_start_date_stage) < 90 then dateadd(day,90,Override_availability_start_date_stage)
      when (LC_DATE_STATUS = 'Low Confidence' or LC_DATE_STATUS is null) and DATEDIFF('days',date_trunc('month', current_date()),Override_availability_start_date_stage) between 91 and 180 then dateadd(day,120,Override_availability_start_date_stage)
      when (LC_DATE_STATUS = 'Low Confidence' or LC_DATE_STATUS is null) and DATEDIFF('days',date_trunc('month', current_date()),Override_availability_start_date_stage) > 180 then dateadd(day,160,Override_availability_start_date_stage)
      else Override_availability_start_date_stage end as FPA_Predicted_availability_start_date
, case when BOOKABLE_AT is not null then BOOKABLE_AT
    when  Actual_Burn_days is null and  Override_guest_bookable_date < CURRENT_DATE then CURRENT_DATE + 3 
    when Actual_Burn_days is null and  greatest(Predicted_availability_start_date,Override_guest_bookable_date) is not null then greatest(Predicted_availability_start_date,Override_guest_bookable_date)
    when  Override_availability_start_date is not null and Override_guest_bookable_date < Override_availability_start_date then Predicted_availability_start_date 
    when  Override_guest_bookable_date is NOT null and Actual_Burn_days is null then Override_guest_bookable_date 
    when BOOKABLE_AT is null and predicted_guest_bookable_date_stage< getdate() then CURRENT_DATE + 3
    when predicted_guest_bookable_date_stage < Predicted_availability_start_date then Predicted_availability_start_date 
    else predicted_guest_bookable_date_stage END as PREDICTED_GUEST_BOOKABLE_DATE
    ,predicted_move_in_date
---metrics
,Actual_Burn_days
,(availability_start_date - sign_date::date) as Actual_Signed_Lead_Time
,(availability_start_date - Triage_idle_started_at::date) as Actual_Onboarding_Lead_Time
,case when Actual_Burn_days is not null and  (availability_start_date !=override_availability_start_date) and datediff(days, to_date(Predicted_availability_start_date),BOOKABLE_AT) <= 0 then delay_burn_days 
      when Actual_Burn_days is not null and (availability_start_date!=override_availability_start_date) then datediff(days, to_date(Predicted_availability_start_date),BOOKABLE_AT)
      when Actual_Burn_days is not null then  Actual_Burn_days
      when  datediff(days , Predicted_availability_start_date,PREDICTED_GUEST_BOOKABLE_DATE) <= 0 then delay_burn_days
      else datediff(days , Predicted_availability_start_date,PREDICTED_GUEST_BOOKABLE_DATE) end as Predicted_BURN_DAYS
,PREDICTED_GUEST_READY_TIME
,DATEADD(DAY,Predicted_BURN_DAYS,FPA_Predicted_availability_start_date) as FPA_PREDICTED_GUEST_BOOKABLE_DATE
---status
,case when  PREDICTED_GUEST_BOOKABLE_DATE > CURRENT_DATE and Predicted_availability_start_date <= CURRENT_DATE THEN 'Behind' 
      when PREDICTED_GUEST_BOOKABLE_DATE  > Predicted_availability_start_date and Predicted_availability_start_date > CURRENT_DATE then 'At Risk' 
      when  PREDICTED_GUEST_BOOKABLE_DATE <= CURRENT_DATE then 'Complete' 
      else 'On Track' END as Progress_Status	
,Case when Ordering_idle_started_at is null then 'Not Complete' else 'Complete' end as Design_status
,Case when bookable_at <= current_date and availability_start_date <=current_date then 'Live'
      when life_status = 'complete' then 'Guest Ready'
      when life_status = 'on_boarding' then 'Onboarding'
      when life_status = 'signed' then 'Signed'
      else life_status end as Onboarding_Status , LC_DATE_STATUS
,current_step
from   stage_prediction_calculation
)

SELECT ONBOARDING_ID,
       ONBOARDING_REF,
       FLATBOOK_ID,
       FLATBOOK_TABLE,
       BUILDING_ID,
       DEAL_ID,
       MOVE_IN_ACTIVE_STARTED_AT,
       TRIAGE_IDLE_STARTED_AT,
       AVAILABILITY_START_DATE,
       BOOKABLE_AT,
       PREDICTED_AVAILABILITY_START_DATE,
       FPA_PREDICTED_AVAILABILITY_START_DATE,
       PREDICTED_GUEST_BOOKABLE_DATE,
       FPA_PREDICTED_GUEST_BOOKABLE_DATE,
       PREDICTED_MOVE_IN_DATE,
       ACTUAL_BURN_DAYS,
       ACTUAL_SIGNED_LEAD_TIME,
       ACTUAL_ONBOARDING_LEAD_TIME,
       PREDICTED_BURN_DAYS,
       PREDICTED_GUEST_READY_TIME,
       PROGRESS_STATUS,
       DESIGN_STATUS,
       ONBOARDING_STATUS,
       LC_DATE_STATUS,
       CURRENT_STEP
FROM   ONBOARING_SPACE 