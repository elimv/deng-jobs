  {{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

select 
concat(du.unit_id, date_trunc('month', date)) as primary_key, 
du.unit_id, 
date_trunc('month', date) as month_date,
last_day(date_trunc('month',date)) as days_in_month,
sum(total_rev)  as total_rev,
sum(str_net) as str_net,
sum(str_cleaning) as str_cleaning,
sum(str_cancelled) as str_cancelled,
sum(ltr) as ltr,
sum(channel_commission) as channel_commission,
sum(case when date_status_derived = 'st_booked' then 1.0 else 0 end)/1.0::float as st_booked_days,
sum(case when date_status_derived = 'st_booked' or date_status_derived = 'st_available' then 1.0 else 0 end)/1.0::float as st_available_days,
sum(case when date_status_derived = 'lt_booked' then 1.0 else 0 end)/1.0::float as lt_booked_days,
sum(case when date_status_derived = 'lt_booked' or date_status_derived = 'lt_available' then 1.0 else 0 end)/1.0::float as lt_available_days,
sum(case when date_status_derived = 'st_booked' or date_status_derived = 'lt_booked'  or date_status_derived = 'st_available' or date_status_derived = 'lt_available' then 1.0 else 0 end)/1.0::float as total_available_days,
sum(case when date_status_derived = 'st_booked' or date_status_derived = 'lt_booked' then 1.0 else 0 end)/1.0::float as total_booked_days,
sum(case when date_status_derived is null then 0 else 1 end) / (1.0 * extract( day from last_day(date_trunc('month', date)))) as implied_units,
sum(case when date_status_derived in ('Employee','Partner') then 1.0 else 0 end)/1.0::float as blocked_days,
s.name as source,
max(du.updated_at) as updated_at
from {{ ref('agg_unit_economics_daily') }} du
left join {{ source('flatbook', 'units') }} u on u.id = du.unit_id
left join {{ source('flatbook', 'sources') }} s on u.source_id = s.id


{% if is_incremental() %}
  WHERE du.updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}

group by 1,2,3, s.name