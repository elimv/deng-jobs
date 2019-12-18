insert into prod_repl.dashboards.pricing_corr_adr (
select city
, date
, u.br_count
, sum(COALESCE(str_net,0)) as str_rev
, sum(case when date_status_adj = 'st_booked' then 1 else 0 end) as st_booked_days
, case when st_booked_days = 0 then 0 else str_rev / st_booked_days end as adr
, count(distinct unit_id) as num_units
from dashboards.daily_unit_economics d
left join dashboards.units_derived u on u.id = d.unit_id
left join flatbook.units on units.id = u.id
where u.life_status not in ('on_boarding','signed')
and city <> 'North Pole'
and date <= approx_dead_date
group by 1,2,3
order by 1,2,3
)
