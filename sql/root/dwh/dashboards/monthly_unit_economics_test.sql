{{
    config(
        materialized='incremental',
                unique_key='primary_key'
    )
}}

with monthly_data as
(
with mu as
(
  select date_trunc('month', date) as year_month, unit_id, case when days_on_str > 120 then 1 else 0 end as is_mature
  from {{ ref('unit_calendars') }}
  where date in
  (
    select distinct date_trunc('month', date) from {{ ref('unit_calendars') }} where date <= dateadd('month',12,date_trunc('month', CURRENT_DATE))
    )
)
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
u.source as source, mu.is_mature as is_mature,
max(du.updated_at) as updated_at
from {{ ref('daily_unit_economics') }} du join  mu on mu.unit_id = du.unit_id
and mu.year_month = date_trunc('month', date) join {{ ref('units_derived') }} u on u.id = du.unit_id
group by 1,2,3, mu.is_mature, u.source
)
,
booking_data as
(
select unit_id,
     date_trunc('month', check_in_dt) as check_in_month ,
     count(date_trunc('month', check_in_dt)) count_bookings
from {{ ref('inquiries_derived') }}
where state = 'booked' and coalesce(inquiries_derived.inquiry_type,'') not in ('EmployeeInquiry','PartnerInquiry')
group by unit_id, date_trunc('month', check_in_dt)
)
select
md.*, bd.count_bookings as count_bookings
from monthly_data md left join booking_data bd on md.unit_id = bd.unit_id and md.month_date = bd.check_in_month

{% if is_incremental() %}
  AND updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }} ) 
{% endif %}
