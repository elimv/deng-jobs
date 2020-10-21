with internal_holds as (
  select
      unit_id,
      b.internal_ref,
      city,
      start_at,
      end_at,
      i.notes,
      i.created_at
  from "PROD_REPL"."DASHBOARDS"."INTERNAL_HOLDS" i
      join "PROD_REPL"."FLATBOOK_PUBLIC"."UNITS" u on i.unit_id = u.id
      join "PROD_REPL"."FLATBOOK_PUBLIC"."BUILDINGS" b on u.building_id = b.id
  where i.ih_type = 'Guest hold (STR)'
      and i.ih_category = 'Booking'
      and i.notes not like '%employee%'
      and i.notes not like '%relo%'
      and i.notes not like '%return%'
      and i.notes not like '%double%'
      and i.notes not like '%Double%'
      and i.notes not like '%lease%'
      and i.notes not like '%test%'
      and i.notes not like '%extension%'
      and i.state = 'live'
      and (date_trunc('day',i.start_at)::date >= dateadd('day',-180,current_date)))


select
    'X' as action,
    to_varchar(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH:MI:SS') as extract_dttm,
    date_trunc('day',current_date)::date as extract_asof_dt,
    'SD' as data_prov_cd,
    b.id as prop_cd,
    date_trunc('day',i.check_in_dt)::date as stay_dt,
    sum(case when i.guest_nb >=6 or h.notes is not null then 1 else 0 end) as grp_rooms_commmitted,
    sum(case when i.state != 'dead' and (i.guest_nb >=6 or h.notes is not null) then 1 else 0 end) as grp_rooms_sold,
    sum(case when i.guest_nb >=6 or h.notes is not null then 1 else 0 end)::numeric  - sum(case when i.state != 'dead' and (i.guest_nb >=6 or h.notes is not null) then 1 else 0 end)::numeric as grp_roooms_remain
from "PROD_REPL"."FLATBOOK_PUBLIC"."INQUIRIES" i
    join "PROD_REPL"."FLATBOOK_PUBLIC"."UNITS" u on i.unit_id = u.id
    join "PROD_REPL"."FLATBOOK_PUBLIC"."BUILDINGS" b on u.building_id = b.id
    left join internal_holds h on u.id = h.unit_id
        and date_trunc('day',h.start_at)::date = date_trunc('day',i.check_in_dt)::date
        and date_trunc('day',h.end_at)::date = date_trunc('day',i.check_out_dt)::date
where date_trunc('day',i.check_out_dt)::date >= dateadd(day,-5,current_date)
      and i.booked_at is not null
group by 1,2,3,4,5,6