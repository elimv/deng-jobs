{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

select distinct onboarding_id,ONBOARDING_REF,flatbook_id,flatbook_table,current_step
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
, to_date(max(case when dsd.step = 'MOVE-IN_ACCESS_DATE' then dsd.started_at else null end)) as Override_MOVE_IN_DATE
, to_date(max(case when dsd.step = 'FINAL_GUEST_READY' then dsd.started_at else null end)) as Override_GUEST_READY_DATE
, to_date(max(case when dsd.step = 'PREDICTED_GUEST_BOOKABLE' then dsd.started_at else null end)) as Override_guest_bookable_date
, to_date(max(case when dsd.step = 'MOVE-IN_DATE' then dsd.started_at else null end)) as Override_MOVE_IN_ACCESS_DATE
from  (select *, last_value(step) over (partition by ONBOARDING_ID order by STARTED_AT) as current_step from 
       {{ref('fact_onboarding_timestamp_stage')}} where data_source not like 'SSOT-Gsheet') as dsd
   group by 1,2,3,4,5
