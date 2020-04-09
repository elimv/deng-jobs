with unit_ids as (
  select
    u.id,
    b.internal_ref as internal_ref,
    u.br_count,
    u.city_id,
    date_trunc('day',u.bookable_at)::date as bookable_at
  from prod_repl.flatbook_public.units u
    join prod_repl.flatbook_public.buildings b on u.building_id = b.id
    join prod_repl.flatbook_public.cities c on u.city_id = c.id
  where u.life_status in ('complete','on_boarding')
        and u.bookable_at is not null
        and u.corporate_sales_booking = false
),
sonder_agg as (
  select
    target_date,
    ui.internal_ref,
    ui.br_count,
    sum(case when ui.bookable_at <= target_date then availability_t_0*occupancy_t_0*price end) as sum_price_occupied,
    sum(case when ui.bookable_at <= target_date then availability_t_0*(1-occupancy_t_0)*price end) as sum_price_available,
    sum(case when ui.bookable_at <= target_date then occupancy_t_0 end) as total_occupancy_t_0,
    sum(case when ui.bookable_at <= target_date then availability_t_0 end) as total_availability_t_0,
    count(distinct uoc.unit_id) as units
  from rm_platform.rm_platform.unit_occupancy_calendar uoc
    join prod_repl.flatbook.date_pricings dp on uoc.unit_id = dp.unit_id and uoc.target_date = dp.price_dt
    join unit_ids ui on uoc.unit_id = ui.id
  where uoc.unit_id in (select id from unit_ids)
    and uoc.data_freshness = (select max(data_freshness) as data_freshness from rm_platform.rm_platform.unit_occupancy_calendar)
    and target_date >= current_date
    and target_date <= current_date + 90
  group by 1,2,3),
sonder_metrics as (
  select
    s.target_date,
    s.internal_ref,
    s.br_count,
    case when datediff('day',current_date,s.target_date) <=30 then 30
    when datediff('day',current_date,s.target_date) <=60 then 60
    when datediff('day',current_date,s.target_date) <=90 then 90 else 0 end as dba_bucket,
    round(l.ltr_price/(1-.3675),0) as ltr_total,
    (case when round((l.ltr_price/(1-.3675))*(1+l.ym_lower_limit),0) > ltr_floor then round((l.ltr_price/(1-.3675))*(1+l.ym_lower_limit),0) else ltr_floor end) as ltr_lower_bound,
    round((l.ltr_price/(1-.3675))*(1+l.ym_upper_limit),0) as ltr_upper_bound,
    round(l.ltr_price/(1-.3675)/30,0) as ltr_nightly,
    round((case when (total_availability_t_0-total_occupancy_t_0) > 0 then sum_price_available/(total_availability_t_0-total_occupancy_t_0) else 0 end),0) as sonder_prices,
    round(avg(sonder_prices) over (partition by s.internal_ref,s.br_count,dba_bucket),0) as avg_month_rate,
    units,
    ra.price_min
  from sonder_agg s
    join "RM_PLATFORM"."RM_PLATFORM"."LTR_PRICING_LIMITS" l on s.internal_ref = l.building_ref and s.br_count = l.br_count
    join "RM_PLATFORM"."RM_PLATFORM"."COMP_PRICE_RATIO_AUTOMATION" ra on s.internal_ref = ra.building_internal_ref
        and s.br_count = ra.br_count and datediff('day',current_date,s.target_date) >= ra.dba_lower_bound and datediff('day',current_date,s.target_date) < ra.dba_upper_bound
    left join "RM_PLATFORM"."RM_PLATFORM"."AUTOMATION_BLACKOUT_DATES" b on s.target_date = b.blackout_date and s.br_count = b.br_count and s.internal_ref = b.building_internal_ref
),
str_post_min as (
  select
    s.*,
    round((case when (s.sonder_prices/s.avg_month_rate)*ltr_nightly < s.price_min then s.price_min else (s.sonder_prices/s.avg_month_rate)*ltr_nightly end),0) as str_post_min, -- column L
    sum(str_post_min) over (partition by s.internal_ref,s.br_count,dba_bucket) as str_post_min_sum
  from sonder_metrics s
  where s.avg_month_rate > 0),
str_final_prices as (
  select
    s.*,
    case when str_post_min_sum>=ltr_upper_bound then 1 when str_post_min_sum<=ltr_lower_bound then -1 else 0 end as breach,
    sum(case when str_post_min > price_min then str_post_min end) over (partition by s.internal_ref, s.br_count,dba_bucket) as non_min_day_sum,
    case when breach =1 then round((case when non_min_day_sum > 0 then (str_post_min_sum - ltr_upper_bound)/non_min_day_sum end),2)
    when breach = -1 then round((case when non_min_day_sum > 0 then (ltr_lower_bound - str_post_min_sum)/non_min_day_sum end),2) else 0 end as percent_change,
    round((case when breach =1 and str_post_min = price_min then price_min when price_min >= (1-percent_change)*str_post_min
           then price_min else str_post_min*(1-percent_change) end),0) as admissable_price
  from str_post_min s),
price_overview as (
  select *,
    sum(admissable_price) over (partition by s.internal_ref, s.br_count,dba_bucket) as reconciled_sum,
    case when reconciled_sum>=ltr_upper_bound then 1 when reconciled_sum<=ltr_lower_bound then -1 else 0 end as breach_check,
    case when breach_check =1 then (reconciled_sum - ltr_upper_bound)
    when breach_check = -1 then (ltr_lower_bound - reconciled_sum) else 0 end as final_gap
from str_final_prices s
where s.target_date <= current_date + 90
),
available_units as (
  select
      c.name as city,
      u.city_id,
      u.building_id,
      b.internal_ref,
      u.br_count,
      p.unit_id,
      p.target_date,
      p.price
  from prod_repl.dashboards.price_histories_new p
     join prod_repl.flatbook_public.units u on p.unit_id = u.id
     join prod_repl.flatbook_public.buildings b on u.building_id = b.id
     join prod_repl.flatbook_public.cities c on b.city_id = c.id
  where p.snapshot_date = (select max(p.snapshot_date) as snapshot_date from prod_repl.dashboards.price_histories_new p)
      and p.status = 'available_days'
      and p.target_date <= current_date + 90
      and p.target_date < u.availability_end_dt
)
select
    a.unit_id,
    p.target_date,
    p.admissable_price as price,
    a.city_id,
    a.building_id,
    a.br_count
from price_overview p
    join available_units a on p.target_date = a.target_date
        and p.internal_ref = a.internal_ref and p.br_count = a.br_count
where p.breach_check = 0
    and p.admissable_price != a.price