{{
    config(
        materialized='table'
    )
}}

with dead_inquiry as (
SELECT 
  auditable_id as inquiry_id, 
  max(audits.created_at) as event_timestamp
FROM prod_repl.flatbook.audits
JOIN prod_repl.flatbook.inquiries i on i.id = audits.auditable_id
WHERE 1=1
      and auditable_type = 'Inquiry'
      and i.state = 'dead'
      and audits.audited_changes LIKE '%%state%%'
      and audits.audited_changes LIKE '%%dead%%'
GROUP BY 1
),

relocations as (
SELECT
  source_inquiry_id,
  original_checkin,
  original_checkout,
  new_inquiry_id,
  new_checkin,
  new_checkout,
  min(created_at) as created_at,
  max(updated_at) as updated_at
FROM prod_repl.flatbook.booking_modifications
WHERE lower(type) like '%relocation%'
GROUP BY 1,2,3,4,5,6  
  ),
  
str_inquiries as
(
SELECT 
  id as inquiry_id,
  status,
  unit_id,
  check_in_dt as checkin,
  check_out_dt as checkout,
  state,
  booked_at,
  min(created_at) as created_at,
  max(updated_at) as updated_at
FROM prod_repl.flatbook.inquiries
WHERE 1=1
GROUP BY 1,2,3,4,5,6,7  
),

orig_inquiry as
(
SELECT
  r.source_inquiry_id,
  i.inquiry_id,
  coalesce(i.booked_at, i.created_at) as booked_at,
  i.unit_id,
  i.checkin,
  i.checkout,
  i.created_at as o_created_at,
  i.updated_at as o_updated_at,
  i.status,
  i.state,
  r.created_at as new_created_at,
  r.updated_at as new_updated_at
FROM str_inquiries i
JOIN relocations r on i.inquiry_id = r.source_inquiry_id
) ,

relo_inquiry as
(
SELECT
  r.source_inquiry_id,
  i.inquiry_id,
  coalesce(i.booked_at, i.created_at) as booked_at,
  i.unit_id,
  i.checkin,
  i.checkout,
  i.created_at as o_created_at,
  i.updated_at as o_updated_at,
  i.status,
  i.state,
  r.created_at as new_created_at,
  r.updated_at as new_updated_at
FROM str_inquiries i
JOIN relocations r on i.inquiry_id = r.new_inquiry_id
),

consolidated as
(
SELECT * FROM relo_inquiry 
UNION 
SELECT * FROM orig_inquiry 
),

relo_dates as
(
SELECT
  c.source_inquiry_id,
  c.inquiry_id,
  s.checkin,
  s.checkout,
  s.booked_at
FROM  
( SELECT 
    source_inquiry_id,
    max(inquiry_id) as inquiry_id
  FROM consolidated
  GROUP BY 1 ) c
LEFT JOIN str_inquiries s on c.inquiry_id = s.inquiry_id  
),

orig_dates as
(
SELECT distinct
  c.source_inquiry_id,
  s.checkin,
  s.checkout,
  coalesce(s.booked_at, s.created_at) as booked_at
FROM consolidated c
LEFT JOIN str_inquiries s on c.source_inquiry_id = s.inquiry_id
)

SELECT 
  c.source_inquiry_id as parent_inquiry_id,
  o.booked_at as parent_inquiry_booked_at,
  o.checkin as parent_inquiry_checkin,
  o.checkout as parent_inquiry_checkout,
  c.inquiry_id,
  c.booked_at,
  c.checkin,
  c.checkout,
  r.checkin as final_checkin,
  r.checkout as final_checkout,
  o.booked_at as final_booked_at,
  row_number() over (partition by c.source_inquiry_id order by c.o_created_at asc) as level,
  c.state,
  case when c.o_created_at::date < r.checkin::date then 'pre-stay'
       when c.o_created_at::date >= r.checkin::date and c.o_created_at::date <= r.checkout::date then 'inter-stay'
       when c.o_created_at::date > r.checkout::date then 'post-stay' end as type,
  c.o_created_at as event_timestamp
FROM consolidated c
LEFT JOIN orig_dates o on c.source_inquiry_id = o.source_inquiry_id
LEFT JOIN relo_dates r on c.source_inquiry_id = r.source_inquiry_id
