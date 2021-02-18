{{
    config(
        materialized="table",
        schema = "staging"
    )
}}
  
with state_durations AS (
           SELECT sih.step_instance_id
              ,sih.state,
              sih.hold_id,
              sih.user_id,
              building_id,
              sih.created_at AS started_at,
              lead(sih.created_at, 1) OVER (PARTITION BY sih.step_instance_id ORDER BY sih.created_at) AS finished_at
             FROM {{source('panorama_public', 'step_instance_histories')}} sih
          )

,PANORAMA_DATA_STEP_DURATIONS as (      
   SELECT s.id AS onboarding_id,
      s.internal_ref as ONBOARDING_REF,s.flatbook_id,s.FLATBOOK_TABLE ,sd.building_id,st.name AS step,
      sd.state,Null as Confidence,
      sd.started_at as started_at,
      sd.finished_at as finished_at, 'Panorama' as DATA_SOURCE
       FROM {{source('panorama_public', 'spaces')}} s
       JOIN {{source('panorama_public', 'pipeline_instances')}} pi ON s.id = pi.space_id
       JOIN {{source('panorama_public', 'step_instances')}} si ON pi.id = si.pipeline_instance_id
       JOIN state_durations sd ON sd.step_instance_id = si.id
       JOIN {{source('panorama_public', 'steps')}} st ON st.id = si.step_id
       )

select distinct * from PANORAMA_DATA_STEP_DURATIONS 

union all

select distinct onboarding_id, fot.ONBOARDING_REF,FLATBOOK_ID,FLATBOOK_TABLE,BUILDING_ID ,ss.STEP,NULL,ts.Confidence, to_date(ss.STARTED_AT) as started_at,to_date(ss.FINISHED_AT) as finished_at,
'SSOT-Gsheet' as DATA_SOURCE from PANORAMA_DATA_STEP_DURATIONS fot
left join (select distinct id,Internal_ref,STARTED_AT,STEP, STARTED_AT as FINISHED_AT  from "DWH"."GSHEET"."ONBOARDING_SSOT_TIME"
    unpivot(STARTED_AT for STEP in (LEASE_COMMENCEMENT, MOVE_IN_ACCESS_DATE, PREDICTED_GUEST_BOOKABLE, MOVE_IN_DATE,FINAL_GUEST_READY))) ss on ss.id = fot.flatbook_id and fot.ONBOARDING_REF = ss.Internal_ref
left join "DWH"."GSHEET"."ONBOARDING_SSOT_TIME" ts on ts.id =fot.flatbook_id and  fot.ONBOARDING_REF = ts.Internal_ref  
