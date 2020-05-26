  {{
    config(
        materialized='table'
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
sum(str_channel_commission) as str_channel_commission,
sum(str_incidentals) as str_incidentals,
sum(str_cancellation_voucher) as str_cancellation_voucher,
sum(str_discounts) as str_discounts,
sum(str_adjustments_revenue) as str_adjustments_revenue,
sum(str_adjustments_expense) as str_adjustments_expense,
sum(ltr_net) as ltr_net,
sum(ltr_cleaning) as ltr_cleaning,
sum(ltr_cancelled) as ltr_cancelled,
sum(ltr_channel_commission) as ltr_channel_commission,
sum(ltr_incidentals) as ltr_incidentals,
sum(ltr_cancellation_voucher) as ltr_cancellation_voucher,
sum(ltr_discounts) as ltr_discounts,
sum(ltr_adjustments_revenue) as ltr_adjustments_revenue,
sum(ltr_adjustments_expense) as ltr_adjustments_expense,
sum(case when date_status_derived = 'st_booked' then 1.0 else 0 end)/1.0::float as st_booked_days,
sum(case when date_status_derived = 'st_booked' or date_status_derived = 'st_available' then 1.0 else 0 end)/1.0::float as st_available_days,
sum(case when date_status_derived = 'lt_booked' then 1.0 else 0 end)/1.0::float as lt_booked_days,
sum(case when date_status_derived = 'lt_booked' or date_status_derived = 'lt_available' then 1.0 else 0 end)/1.0::float as lt_available_days,
sum(case when date_status_derived = 'st_booked' or date_status_derived = 'lt_booked'  or date_status_derived = 'st_available' or date_status_derived = 'lt_available' then 1.0 else 0 end)/1.0::float as total_available_days,
sum(case when date_status_derived = 'st_booked' or date_status_derived = 'lt_booked' then 1.0 else 0 end)/1.0::float as total_booked_days,
sum(case when coalesce(date_status_derived, 'not available') = 'not available' then 0 else 1 end) / (1.0 * extract( day from last_day(date_trunc('month', date)))) as implied_units,
sum(case when date_status_derived in ('Employee','Partner') then 1.0 else 0 end)/1.0::float as blocked_days,
s.name as source
from {{ ref('agg_unit_economics_daily') }} du
left join {{ source('flatbook', 'units') }} u on u.id = du.unit_id
left join {{ source('flatbook', 'sources') }} s on u.source_id = s.id


{% if is_incremental() %}
  WHERE du.updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}

group by 1,2,3,4,32