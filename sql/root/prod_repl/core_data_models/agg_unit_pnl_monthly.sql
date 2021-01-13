 {{
    config(
        materialized="table",
        schema = "staging"
    )
}}

with
building as (select building_id,count(*) building_size
                  from {{ref('dim_unit')}}
                  group by 1),
agg_monthly as (select agg.unit_id
                ,u.source
                ,b.building_id
               ,date_trunc('month', agg.date) as month_date
               ,b.building_size
               ,ct.currency_code
               ,sum(case when lower(fi.rental_site_name)='sonder website' then coalesce(agg.total_rev,0) else 0 end) as total_sonder_rev
               ,sum(case when agg.table_source='Not Applicable' then 0 else coalesce(agg.total_rev,0) end)  as total_rev
               ,sum(case when agg.table_source='Not Applicable' then 0 else coalesce(agg.str_discounts,0)+coalesce(agg.ltr_discounts,0) end) as total_discounts
               ,sum(case when lower(fi.table_source)='inquiries' and (fi.payment_plan_present = FALSE or fi.payment_plan_present is null )then agg.total_rev else 0 end) non_lease_total
               ,sum(case when lower(fi.table_source)='lease_inquiries' or (lower(fi.table_source)='inquiries' and fi.payment_plan_present = TRUE) then agg.total_rev else 0 end) lease_total
                FROM {{ref('agg_unit_economics_daily')}} agg
                JOIN {{ref('dim_unit')}} u ON u.id=agg.unit_id
                JOIN {{ref('dim_city')}} ct ON u.city_id = ct.id
                JOIN building b on b.building_id=u.building_id
                LEFT JOIN {{ref('fact_inquiry')}} fi ON agg.date_status_id = fi.inquiry_id and agg.table_source = fi.table_source
                group by 1,2,3,4,5,6)
select agg.unit_id,
agg.building_id,
agg.month_date,
agg.building_size,
agg.total_sonder_rev,
agg.total_rev,
agg.total_discounts,
agg.non_lease_total,
agg.lease_total,
(-rs.monthly_rent / COALESCE(ce.rate,1)) AS rent
from agg_monthly agg
INNER JOIN {{source('dashboards', 'rent_schedule_monthly')}} rs ON agg.month_date = rs.date AND agg.unit_id = rs.unit_id -- earlier LEFT JOIN. converting to inner to avoid unwanted records from daily table
LEFT JOIN {{source('dashboards', 'currency_exchange_monthly')}} ce ON agg.currency_code= ce.base AND ce.target = 'USD'
         AND ce.dt = (CASE WHEN agg.month_date <= date_trunc('month',current_date) THEN agg.month_date ELSE date_trunc('month',current_date) END)  --need to do left join as USD to USD not available
LEFT JOIN {{source('utils', 'temp_montreal_adj_rent')}} t1 ON agg.unit_id = t1.unit_id
where lower(source) <> 'partnership'
union all
--Source=Partnership is missing in dashboards.rent_schedule_monthly
select agg.unit_id,
agg.building_id,
agg.month_date,
agg.building_size,
agg.total_sonder_rev,
agg.total_rev,
agg.total_discounts,
agg.non_lease_total,
agg.lease_total,
(-rs.monthly_rent / COALESCE(ce.rate,1)) AS rent
from agg_monthly agg
LEFT JOIN {{source('dashboards', 'rent_schedule_monthly')}} rs ON agg.month_date = rs.date AND agg.unit_id = rs.unit_id -- earlier LEFT JOIN. converting to inner to avoid unwanted records from daily table
LEFT JOIN {{source('dashboards', 'currency_exchange_monthly')}} ce ON agg.currency_code= ce.base AND ce.target = 'USD'
         AND ce.dt = (CASE WHEN agg.month_date <= date_trunc('month',current_date) THEN agg.month_date ELSE date_trunc('month',current_date) END)
LEFT JOIN {{source('utils', 'temp_montreal_adj_rent')}} t1 ON agg.unit_id = t1.unit_id
where lower(source) = 'partnership'
