with internal_holds as (
select
date_trunc('month', date)::date as month_date,
city,
sum(case when date_status = 'internal_hold' then 1 else 0 end) as total_internal_holds
from {{ ref('daily_unit_economics') }} du
left join {{ ref('units_derived') }} u
on du.unit_id = u.id
where date_trunc('month', date) >= '2018-01-01'
--and u.source = 'leasing'
group by 1,2),


monthly_metrics as (
with monthly_data as (
select mu.month_date,
u.city,
sum(total_rev) as total_rev,
sum(COALESCE(str_net,0)) + sum(COALESCE(str_cleaning,0)) + sum(COALESCE(str_cancelled,0)) as str_total,
sum(COALESCE(str_net,0)) + sum(COALESCE(str_cancelled,0)) as str_net,
sum(COALESCE(str_cancelled,0)) as str_cancelled,
sum(ltr) as ltr,
sum(cc_fees) as cc_fees,
sum(channel_commission) as channel_commission,
sum(str_cleaning) as str_cleaning,
sum(total_available_days) as total_available_days,
sum(st_available_days) as st_available_days,
sum(total_available_days) -  sum(st_available_days) as lt_available_days,
sum(total_booked_days) as total_booked_days,
sum(st_booked_days) as st_booked_days,
sum(total_booked_days) -  sum(st_booked_days) as lt_booked_days,
sum(count_bookings) as checkouts,
count(distinct case when date_trunc('month',u.availability_start_dt) =  mu.month_date then unit_id end) as takeover_units,
count(distinct case when date_trunc('month',u.bookable_at) <=  mu.month_date and date_trunc('month',u.approx_dead_date) > mu.month_date then unit_id end) as live_units

from {{ ref('monthly_unit_economics') }} mu
left join {{ ref('units_derived') }} u on mu.unit_id = u.id
where mu.month_date >= '2018-01-01'
--and u.source = 'leasing'
and u.life_status not in ('on_boarding','signed')
group by 1,2
order by 2,1)
select monthly_data.*,
case when st_available_days = 0 then 0 else str_net/st_available_days end as str_net_revPAR,
case when st_available_days = 0 then 0 else str_total/st_available_days end as str_total_revPAR,
case when total_available_days = 0 then 0 else total_rev/total_available_days end as blended_revPAR,
case when st_booked_days = 0 then 0 else str_net/st_booked_days end as str_net_ADR,
case when st_booked_days = 0 then 0 else str_total/st_booked_days end as str_total_ADR,
case when total_booked_days = 0 then 0 else total_rev/total_booked_days end as blended_ADR,
case when st_available_days = 0 then 0 else st_booked_days/st_available_days end as str_OR,
case when total_available_days = 0 then 0 else total_booked_days/total_available_days end as blended_OR
from monthly_data
)

select mm.*, i.total_internal_holds
from monthly_metrics mm
left join internal_holds i on i.month_date = mm.month_date and i.city = mm.city
