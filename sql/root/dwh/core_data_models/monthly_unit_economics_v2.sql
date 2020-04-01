  {{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

select concat(du.unit_id, date_trunc('month', date)) as primary_key, du.unit_id, date_trunc('month', date) as month_date,
sum(total_rev)  as total_rev,
sum(str_net) as str_net,
sum(str_cleaning) as str_cleaning,
sum(str_cancelled) as str_cancelled,
sum(ltr) as ltr,
sum(rent) as rent ,
sum(total_direct_costs) as total_direct_costs,
sum(turnover) as turnover,
sum(channel_commission) as channel_commission,
sum(cc_fees) as cc_fees,
sum(customer_service) as customer_service,
sum(ha_costs) as ha_costs,
sum(utilities) as utilities,
sum(other_direct_costs) as other_direct_costs,
sum(contribution) as contribution,
sum(case when date_status_adj = 'st_booked' then 1.0 else 0 end)/1.0::float as st_booked_days,
sum(case when date_status_adj = 'st_booked' or date_status_adj = 'st_available' then 1.0 else 0 end)/1.0::float as st_available_days,
sum(case when date_status_adj = 'st_booked' or date_status_adj = 'lt_booked'  or date_status_adj = 'st_available' or date_status_adj = 'lt_available' then 1.0 else 0 end)/1.0::float as total_available_days,
sum(case when date_status_adj = 'st_booked' or date_status_adj = 'lt_booked' then 1.0 else 0 end)/1.0::float as total_booked_days,
sum(case when date_status is null then 0 else 1 end) / (1.0 * extract( day from last_day(date_trunc('month', date)))) as implied_units,
sum(case when date_status in ('Employee','Partner') then 1.0 else 0 end)/1.0::float as blocked_days,
s.name as source,
max(du.updated_at) as updated_at
from {{ ref('daily_unit_economics_v2') }} du
left join {{ source('flatbook', 'units') }} u on u.id = du.unit_id
left join {{ source('flatbook', 'sources') }} s on u.source_id = s.id
group by 1,2,3, s.name

{% if is_incremental() %}
  WHERE updated_at::timestamp_ntz > (select dateadd('day',-1,max(updated_at::timestamp_ntz)) from {{ this }} ) 
{% endif %}