{{
    config(
        materialized='table'
    )
}}

select
    id,
    start_at,
    end_at,
    title,
    unit_id,
    created_at,
    updated_at,
    uniq_key,
    creator_id,
    remind_me,
    relocation,
    last_reminder_dt,
    state,
    internal_hold_type_id,
    notes,
    checklist_task_created_at,
    archived_at,
    previous_hold_type
from {{source('flatbook', 'internal_holds')}}