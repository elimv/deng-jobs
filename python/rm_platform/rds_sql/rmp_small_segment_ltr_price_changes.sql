with unit_ids as (
  select
    u.id,
    b.internal_ref as internal_ref,
    u.br_count,
    u.city_id,
    date_trunc('day',u.bookable_at)::date as bookable_at,
    date_trunc('day',u.availability_end_dt)::date as availability_end_dt
  from flatbook.units u
    join flatbook.buildings b on u.building_id = b.id
  join flatbook.cities c on u.city_id = c.id
  where 1=1
        and u.load_date = (select max(load_date) as load_date from flatbook.units)
        and b.load_date = (select max(load_date) as load_date from flatbook.buildings)
        and c.load_date = (select max(load_date) as load_date from flatbook.cities)
        and u.life_status in ('complete','on_boarding')
        and u.bookable_at is not null
        and u.corporate_sales_booking = false

),
sonder_agg as (
  select
    uoc.target_date,
    ui.internal_ref,
    ui.br_count,
    case when (uoc.target_date::date - current_date::date) <=29 then 30
         when (uoc.target_date::date - current_date::date) <=59 then 60
         when (uoc.target_date::date - current_date::date) <=89 then 90 else 0 end as dba_bucket,
    sum(case when ui.bookable_at <= uoc.target_date then uoc.availability_t_0*uoc.occupancy_t_0*dp.price end) as sum_price_occupied,
    sum(case when ui.bookable_at <= uoc.target_date then uoc.availability_t_0*(1-uoc.occupancy_t_0)*dp.price end) as sum_price_available,
    sum(case when ui.bookable_at <= uoc.target_date then uoc.occupancy_t_0 end) as total_occupancy_t_0,
    sum(case when ui.bookable_at <= uoc.target_date then uoc.availability_t_0 end) as total_availability_t_0,
    count(distinct uoc.unit_id) as units
  from rm_platform.unit_occupancy_calendar uoc
    join flatbook.date_pricings dp on uoc.unit_id = dp.unit_id and uoc.target_date = dp.price_dt
    join unit_ids ui on uoc.unit_id = ui.id
  where uoc.unit_id in (select id from unit_ids)
    and dp.load_date = (select max(load_date) as load_date from flatbook.date_pricings)
    and uoc.data_freshness = (select max(data_freshness) as data_freshness from rm_platform.unit_occupancy_calendar)
    and uoc.target_date >= current_date
    and uoc.target_date <= current_date + 89
    and uoc.target_date < ui.availability_end_dt
  group by 1,2,3,4
),
availability as (select target_date,
  internal_ref,
  br_count,
  case when (target_date::date - current_date::date)<=29 then 30
       when (target_date::date - current_date::date)<=59 then 60
       when (target_date::date - current_date::date)<=89 then 90 else 0 end as dba_bucket_av,
  case when total_occupancy_t_0/total_availability_t_0 = 1 then 0 else 1 end as blocked_days --100 pct Occupancy days
  from sonder_agg
  where total_availability_t_0 !=0
),
available_days as (select internal_ref,
  br_count,
  dba_bucket_av,
  sum(blocked_days) as total_available_days
  from availability
  group by 1,2,3
),
price_mins as (
select distinct city, building_internal_ref, br_count, price_min
 from rm_platform.comp_price_ratio_automation
),
sonder_metrics as (
  select
    s.target_date,
    s.internal_ref,
    s.br_count,
    s.dba_bucket,
    av.total_available_days as total_available_days,
    --snowflake query part- column names carry over as-is
    /*round(l.ltr_price/(1-.353)/30*av.total_available_days,0) as ltr_total,
    round(ltr_floor/(1-.353)/30*av.total_available_days,0) as ltr_floor_adj,
    (case when round((ltr_total)*(1+l.ym_lower_limit),0) > ltr_floor_adj then round((ltr_total)*(1+l.ym_lower_limit),0) else ltr_floor_adj end) as ltr_lower_bound,
    round((ltr_total)*(1+l.ym_upper_limit),0) as ltr_upper_bound,
    round((case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end),0) as sonder_prices,
    round(avg(sonder_prices) over (partition by s.internal_ref,s.br_count,dba_bucket),0) as avg_month_rate,
    round(sum(sonder_prices) over (partition by s.internal_ref,s.br_count,dba_bucket),0) as sum_month_rate,*/
    --snowflake query part- column names carry over as-is replaced w postgres syntax
    round((l.ltr_price/(1-.353)/30*av.total_available_days)::numeric,0) as ltr_total,
    round((l.ltr_floor/(1-.353)/30*av.total_available_days)::numeric,0) as ltr_floor_adj,
    round((case when (l.ltr_price/(1-.353)/30*av.total_available_days)*(1+l.ym_lower_limit) > l.ltr_floor/(1-.353)/30*av.total_available_days then (l.ltr_price/(1-.353)/30*av.total_available_days)*(1+l.ym_lower_limit) else l.ltr_floor/(1-.353)/30*av.total_available_days end)::numeric,0) as ltr_lower_bound,
    round(((l.ltr_price/(1-.353)/30*av.total_available_days)*(1+l.ym_upper_limit))::numeric,0) as ltr_upper_bound,
    round((case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end)::numeric,0) as sonder_prices,
    round((avg(case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end) over (partition by s.internal_ref,s.br_count,dba_bucket))::numeric,0) as avg_month_rate,
    round((sum(case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end) over (partition by s.internal_ref,s.br_count,dba_bucket))::numeric,0) as sum_month_rate,
    units,
    ra.price_min
  from sonder_agg s
    join rm_platform.ltr_pricing_limits l on s.internal_ref = l.building_ref and s.br_count = l.br_count
    join available_days as av on s.internal_ref = av.internal_ref and s.br_count = av.br_count and s.dba_bucket = av.dba_bucket_av
    join price_mins as ra on s.internal_ref = ra.building_internal_ref and s.br_count = ra.br_count
    left join rm_platform.automation_blackout_dates b on s.target_date = b.blackout_date and s.br_count = b.br_count and s.internal_ref = b.building_internal_ref
  where av.total_available_days != 0
  --and sonder_prices !=0 (snowflake query part- column names carry over as-is)
  and case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end !=0
  and s.target_date - current_date >= l.dba_lower_limit
  and s.target_date - current_date <= l.dba_upper_limit
  and l.ltr_price > 0
),
breach as (
  select s.*,
  case when sum_month_rate>=ltr_upper_bound then 1 when sum_month_rate<=ltr_lower_bound then -1 else 0 end as breach
  from sonder_metrics s
  where s.avg_month_rate > 0
),
gap as (
  select *,
  case when (sum_month_rate-ltr_upper_bound)>.15*sum_month_rate then .15 --upper guardrail on first change is 15 pct
  when (sum_month_rate-ltr_lower_bound)<-.15*sum_month_rate then -.15 --lower guardrail on first change is -15 pct
  else 0 end as gap
  from breach
),
ltr_nightly as (
  select *,
  case when breach = 1 and gap =.15 then round((sum_month_rate*(1-.15)/total_available_days),0)
  when breach = 1 and gap = 0 then round((ltr_upper_bound/total_available_days),0)
  when breach = -1 and gap = -.15 then round((sum_month_rate*(1+.15)/total_available_days),0)
  when breach = -1 and gap = 0 then round((ltr_lower_bound/total_available_days),0)
  else 0 end as ltr_nightly
  from gap
),
str_post_min as (
  select
    ln.*,
    round((case when ln.sonder_prices = 0 then 0
           when ltr_nightly = 0 then ln.sonder_prices
           when (ln.sonder_prices/ln.avg_month_rate)*ltr_nightly < ln.price_min then ln.price_min
           else (ln.sonder_prices/ln.avg_month_rate)*ltr_nightly end)::numeric,0) as str_post_min, -- column L
    --sum(str_post_min) over (partition by s.internal_ref,s.br_count,dba_bucket) as str_post_min_sum
    sum(round((case when ln.sonder_prices = 0 then 0
           when ltr_nightly = 0 then ln.sonder_prices
           when (ln.sonder_prices/ln.avg_month_rate)*ltr_nightly < ln.price_min then ln.price_min
           else (ln.sonder_prices/ln.avg_month_rate)*ltr_nightly end)::numeric,0)) over (partition by ln.internal_ref,ln.br_count,dba_bucket) as str_post_min_sum
  from ltr_nightly ln
),
str_final_prices as (
  select
    s.*,
    sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket) as non_min_day_sum,
    /*case when breach = 1 then (case when non_min_day_sum > 0 then (ltr_upper_bound - str_post_min_sum)/non_min_day_sum end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end as percent_change_second_check,*/
    case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end as percent_change_second_check,
    /*case when percent_change_second_check >.05 then .05
         when percent_change_second_check <-.05 then -.05
         else percent_change_second_check end as percent_change_second,*/
    case when (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) >.05 then .05
         when (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) <-.05 then -.05
         else (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) end as percent_change_second,
    /*ceiling((case when breach =1 and str_post_min = price_min then price_min when price_min >= (1+percent_change_second)*str_post_min
           then price_min else str_post_min*(1+percent_change_second) end)) as admissable_price*/
    round(((case when breach =1 and str_post_min = price_min then price_min when price_min >= (1+(case when (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) >.05 then .05
         when (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) <-.05 then -.05
         else (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) end ))*str_post_min
           then price_min else str_post_min*(1+(case when (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) >.05 then .05
         when (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) <-.05 then -.05
         else (case when breach = 1 then (case when (sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) > 0 then (ltr_upper_bound - str_post_min_sum)/(sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket)) end)
         when breach =-1 then ((ltr_lower_bound - str_post_min_sum)/str_post_min_sum)
         else 0 end) end)) end))::numeric,0) as admissable_price
  from str_post_min s
),
price_overview as (
  select *,
    sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket) as reconciled_sum,
    --case when reconciled_sum>=ltr_upper_bound then 1 when reconciled_sum<=ltr_lower_bound then -1 else 0 end as breach_check,
    case when (sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket))>=ltr_upper_bound then 1
         when (sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket))<=ltr_lower_bound then -1
         else 0 end as breach_check,
    /*case when breach_check =1 then (reconciled_sum - ltr_upper_bound)
         when breach_check = -1 then (ltr_lower_bound - reconciled_sum) else 0 end as final_gap*/
    case when (    case when (sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket))>=ltr_upper_bound then 1
         when (sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket))<=ltr_lower_bound then -1
         else 0 end) =1 then ((sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket)) - ltr_upper_bound)
         when (    case when (sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket))>=ltr_upper_bound then 1
         when (sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket))<=ltr_lower_bound then -1
         else 0 end) = -1 then (ltr_lower_bound - (sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket)))
         else 0 end as final_gap
from str_final_prices s
where s.target_date <= current_date + 89
),
available_units as (
  select
      c.name as city,
      b.internal_ref,
      u.br_count,
      u.city_id,
      u.building_id,
      p.unit_id,
      p.target_date
  from rm_platform.unit_occupancy_calendar p
     join flatbook.units u on p.unit_id = u.id
     join flatbook.buildings b on u.building_id = b.id
     join flatbook.cities c on b.city_id = c.id
  where p.data_freshness = (select max(data_freshness) from rm_platform.unit_occupancy_calendar)
      and u.load_date = (select max(load_date) as load_date from flatbook.units)
      and b.load_date = (select max(load_date) as load_date from flatbook.buildings)
      and c.load_date = (select max(load_date) as load_date from flatbook.cities)
      and p.occupancy_t_0 = 0
      and p.availability_t_0 = 1
      and p.target_date <= '2020-07-01'
      and p.target_date < u.availability_end_dt
      and u.life_status in ('complete','on_boarding')
      and u.bookable_at is not null
      and u.corporate_sales_booking = false
)
select
  a.unit_id,
  a.target_date,
  p.admissable_price as price,
  a.city_id,
  a.building_id,
  a.br_count,
  current_date as load_date
from available_units a
   join price_overview p on a.target_date = p.target_date and a.internal_ref = p.internal_ref and a.br_count = p.br_count
where p.target_date <= '2020-07-01'