{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

with dead_inquiry as (
	SELECT auditable_id as inquiry_id, 
	max(audits.created_at) as dead_date
    
    FROM {{ source('flatbook', 'audits') }}
    JOIN  {{source('flatbook', 'inquiries')}} i ON i.id = audits.auditable_id
    
    WHERE auditable_type = 'Inquiry'
        and i.state = 'dead'
        and audits.audited_changes like '%%state%%'
        and audits.audited_changes like '%%dead%%'
    GROUP BY 1 
),

 cgs_inquiry as (
  with groups as (
      select distinct u.id as user_id
      , u.name as user_name
      , u.username as user_email
      , g.name as group_name
      , case when g.name not ilike '%sales%' 
              and g.name not ilike '%CHET Denver%' 
              and g.name not ilike '%trust%' 
             then TRUE 
             else FALSE 
             end as get_team
      from {{source('salesforce','user')}} u
      left join {{source('salesforce','group_member')}} gm on gm.user_or_group_id = u.id
      left join {{source('salesforce','"GROUP"')}}  g on g.id = gm.group_id
      where g.type = 'Regular' 
    )
    select distinct s.user_id
    , user_name
    , user_email,f.id as flatbook_id, ic.auditable_id as inquiry_id
    , listagg(get_team, ' | ') within group (order by group_name) over (partition by s.user_id) as get_team_groups
    , contains(get_team_groups, 'true') as is_cgs -- if person is on any GET team, treat them as GET
    from groups s
  left join {{source('flatbook_public','users')}} f on concat(f.first_name::varchar, ' ', f.last_name::varchar) = s.user_name or f.email = s.user_email
  left join {{source('flatbook','audits')}} ic on f.id = ic.user_id
    where  ic.auditable_type = 'Inquiry'
    and ic.action = 'create'
    and ic._fivetran_deleted = FALSE ),

str_inquiries as
(
SELECT
    str.id as inquiry_id,
    str.inquiry_dt,
    str.created_at,
    str.account_id as guest_account_id,
    coalesce(str.unit_id,u.id) as unit_id,
    coalesce(b.city_id,u.city_id) as city_id,
    c.name as city,
    coalesce(c.country,b.country) as country,
    coalesce(c.timezone,b.timezone) as timezone,
    coalesce(str.quote_currency,c.currency) as currency_code,
    str.check_in_dt,
    str.check_out_dt,
    datediff('day',str.check_in_dt,str.check_out_dt) as length_of_stay,
    coalesce(datediff('day',convert_timezone('UTC',u.timezone,str.booked_at::timestamp_ntz),str.check_in_dt),0) as days_before_arrival,
    str.uniq_key as booking_id,
    str.booked_at as booked_at,
    str.updated_at as updated_at,
    di.dead_date as cancelled_date,
    str.state,
    str.state as state_derived,
    str.lts_no_shuffling,
    str.rental_site_id,
    case when coalesce(str.rental_site_id,0) in (0,9,19) then 'Sonder Direct'
         else r.name end as rental_site_name,
    case  when str.rental_site_id in  (1,2,13,12,3) and (coalesce(str.source,'manual')='manual') and cgs.inquiry_id is not null then  'manual_cgs' 
          when coalesce(str.rental_site_id,0) not in (1,2,13,12,3) and (coalesce(str.source,'manual')='manual') and sv.inquiry_id is not null then 'manual_inbound'
          when coalesce(str.rental_site_id,0) not in (1,2,13,12,3) and (coalesce(str.source,'manual')='manual') and cgs.inquiry_id is not null then  'manual_cgs' 
    else str.source end as booking_mode,
    case when coalesce(str.type, 'GuestInquiry') in  ('' ,'RelocationInquiry')  then 'GuestInquiry'
         else coalesce(str.type, 'GuestInquiry') end as inquiry_type,
    'inquiries' as table_source,
    row_number() over (partition by unit_id,concat(check_in_dt, check_out_dt), str.state order by str.updated_at desc) as row_num

FROM {{source('flatbook','inquiries')}} str
LEFT JOIN {{source('flatbook','units')}} u ON str.unit_id = u.id
LEFT JOIN {{source('flatbook','cities')}} c ON u.city_id = c.id
LEFT JOIN {{source('flatbook_public', 'buildings')}} b ON u.building_id = b.id and lower(b._fivetran_deleted) = 'false' --buildings table not available in prod_repl.flatbook
LEFT JOIN {{source('flatbook', 'rental_sites')}} r ON str.rental_site_id = r.id
LEFT JOIN dead_inquiry di ON di.inquiry_id=str.id
LEFT JOIN {{source('salesforce','sales_view')}} sv on sv.inquiry_id::varchar = str.id::varchar
left join cgs_inquiry cgs on cgs.inquiry_id = str.id 
WHERE c.name not ilike 'north pole'

{% if is_incremental() %}
WHERE str.updated_at::timestamp_ntz > (SELECT max(updated_at::timestamp_ntz) FROM {{ this }})
{% endif %}
)
,

ltr_inquiries as
(
SELECT
    ltr.id as inquiry_id,
    ltr.signed_dt as inquiry_dt,
    ltr.created_at,
    ltr.account_id as guest_account_id,
    coalesce(ltr.unit_id,u.id) as unit_id,
    coalesce(b.city_id,u.city_id) as city_id,
    coalesce(c.name,ltr.city) as city,
    coalesce(c.country,b.country) as country,
    coalesce(c.timezone,b.timezone) as timezone,
    coalesce(ltr.currency,c.currency) as currency_code,
    ltr.start_dt as check_in_dt,
    ltr.end_dt as check_out_dt,
    datediff('day',ltr.start_dt,ltr.end_dt) as length_of_stay,
    coalesce(datediff('day',coalesce(convert_timezone(u.timezone,'UTC',(LEAST(ltr.signed_dt,ltr.start_dt))::timestamp_ntz),(convert_timezone(u.timezone,'UTC',ltr.signed_dt::timestamp_ntz)), LEAST((convert_timezone(u.timezone,'UTC',ltr.start_dt::timestamp_ntz)),ltr.created_at),ltr.created_at),(convert_timezone(u.timezone,'UTC',ltr.start_dt::timestamp_ntz))),0) as days_before_arrival,
    ltr.uniq_key as booking_id,
    coalesce(convert_timezone(u.timezone,'UTC',(LEAST(ltr.signed_dt,ltr.start_dt))::timestamp_ntz),(convert_timezone(u.timezone,'UTC',ltr.signed_dt::timestamp_ntz)), LEAST((convert_timezone(u.timezone,'UTC',ltr.start_dt::timestamp_ntz)),ltr.created_at),ltr.created_at) as booked_at,
    ltr.updated_at as updated_at,
    null as cancelled_date,
    ltr.state,
    case when ltr.state in ('rented', 'completed') then 'booked'
         when ltr.state in ('pending') then 'on_hold'
         else ltr.state end as state_derived,
    null as lts_no_shuffling,
    ltr.rental_site_id,
    case when coalesce(ltr.rental_site_id,0) in (0,9,19) then 'Sonder Direct'
         else r.name end as rental_site_name,
    case  when coalesce(ltr.rental_site_id,0) not in (1,2,13,12,3) and (coalesce(ltr.booking_mode,'manual')='manual') and sv.lease_inquiry_id is not null then 'manual_inbound'
          else ltr.booking_mode end as booking_mode,
    ltr.category as inquiry_type,
    'lease_inquiries' as table_source

FROM {{source('flatbook','lease_inquiries')}} ltr
LEFT JOIN {{source('flatbook','units')}} u ON u.id = ltr.unit_id
LEFT JOIN {{source('flatbook','cities')}} c ON ltr.city = c.name
LEFT JOIN {{source('flatbook_public', 'buildings')}} b ON u.building_id = b.id AND lower(b._fivetran_deleted) = 'false' --buildings table not available in prod_repl.flatbook
LEFT JOIN {{source('flatbook', 'rental_sites')}} r ON ltr.rental_site_id = r.id
LEFT JOIN {{source('salesforce','sales_view')}} sv on sv.lease_inquiry_id::varchar = ltr.id::varchar
LEFT JOIN prod_repl.netsuite_modeled.fact_lease_inquiries ml
ON ltr.id = ml.inquiry_id

WHERE ltr.id <> 8744 --open asana task to resolve this.  It's an error from a hotel takeover data migration.
AND c.name not ilike 'north pole'

{% if is_incremental() %}
and ltr.updated_at::timestamp_ntz > (SELECT max(updated_at::timestamp_ntz) FROM {{ this }})
{% endif %}
),

base as (
SELECT
    str.inquiry_id,
    str.inquiry_dt,
    str.created_at,
    str.guest_account_id,
    str.unit_id,
    str.city_id,
    str.city,
    str.country,
    str.timezone,
    str.currency_code,
    str.check_in_dt,
    str.check_out_dt,
    str.length_of_stay,
    str.days_before_arrival,
    str.booking_id,
    str.booked_at,
    str.updated_at,
    str.cancelled_date,
    str.state,
    str.state_derived,
    str.lts_no_shuffling,
    str.rental_site_id,
    str.rental_site_name,
    str.booking_mode,
    str.inquiry_type,
    str.table_source
FROM str_inquiries str
WHERE (str.row_num=1 and str.state = 'booked')
  or str.state <> 'booked'


UNION

SELECT
ltr.*

FROM
ltr_inquiries ltr),

revenue as (
SELECT
    inquiry_id
    ,table_source
    ,payment_plan_present as payment_plan_present
    ,case when count(distinct payment_plan_present) over (partition by inquiry_id, table_source) > 1 then TRUE else payment_plan_present end as payment_plan_derived
    ,row_number() over (partition by inquiry_id, table_source order by inquiry_id, table_source) as rn
    ,sum(case when item_type != 'Combined' and item_type not ilike '%tax%' and trim(lower(item_type)) not in ('vat','gst','city','exempt','county','state','hst','pst','channel commission','channel transaction fee (long term)', 'channel transaction fee','discount','member discount','price match','promotional discount','length of stay discount', 'hospitality discount') then charge_local else 0 end) as total_local
    ,sum(case when item_type = 'Combined' or item_type ilike '%tax%' or trim(lower(item_type)) in ('vat','gst','city','exempt','county','state','hst','pst') then charge_local else 0 end) as taxes_local
    ,sum(case when trim(lower(item_type)) in ('other fee','other','corporate','corporate lease revenue','outstanding bill','oustanding bill','student lease revenue','rent','base fee','lease inquiry','refund - offsetting revenue - leasing','others','credit card - chargebacks','relocation','eci/lco fee','voucher','short term', 'channel commission','channel transaction fee (long term)', 'channel transaction fee','discount','member discount','price match','promotional discount','length of stay discount', 'hospitality discount') then charge_local else 0 end) as base_local
    ,sum(case when trim(lower(item_type)) ilike ('%cleaning%') then charge_local else 0 end) as cleaning_local
    ,sum(case when (trim(lower(item_type)) in ('corporate housing - leasing - parking','corporate housing - leasing - pet fee','student leasing - partnership - incidental revenue','student leasing - leasing - pet fee','food and beverage','utilities','damage','parking','additional charge - damages - furniture & fixture','additional charge - shipping','additional charge - damages - unit','additional charge - damages - building','additional charge - lost keys','additional charge - towels/linens','corporate housing - partnership - parking revenue','student long term - leasing - incidental','corporate housing - leasing - incidental')
            or trim(lower(item_type)) like ('%additional charge%')) then charge_local else 0 end) as incidentals_local
    ,sum(case when trim(lower(item_type)) in ('channel commission','channel transaction fee (long term)', 'channel transaction fee') then charge_local*-1 else 0 end) as channel_commission_local
    ,sum(case when trim(lower(item_type)) in ('discount','member discount','price match','promotional discount','length of stay discount') then charge_local*-1 else 0 end) as discounts_local
    ,sum(case when trim(lower(item_type)) in ('hospitality discount') then charge_local*-1 else 0 end) as hospitality_discount_local
FROM {{ref('fact_revenue')}}
GROUP BY 1,2,3
)

SELECT
     base.*
    ,revenue.payment_plan_derived as payment_plan_present
    ,revenue.total_local
    ,revenue.taxes_local
    ,revenue.cleaning_local
    ,revenue.channel_commission_local
    ,revenue.discounts_local
    ,revenue.incidentals_local
    ,revenue.base_local
    ,revenue.hospitality_discount_local
FROM base
LEFT JOIN revenue ON base.inquiry_id = revenue.inquiry_id and base.table_source = revenue.table_source and revenue.rn = 1
