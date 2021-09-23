{{
    config(
        materialized="table"
    )
}}

-- Since hard bookable nights is calculated based on continuous 30 days full building hold, it can change for the month in
-- next leading months. Hence we have to look for the snapshot of particular month end and next month end to see the right
-- metric.



WITH get_month_dates AS
(

-- Hard bookable nights was added in agg_unit_economics_monthly in the month of august and hence we are loading data only
-- after that directly from agg_unit_economics_monthly

-- This gives the dates for current month for which data needs to be loaded
SELECT DISTINCT d.month_start_date as month_start_date
  , d.month_end_date as month_end_date
  , d.month_end_date as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
  WHERE d.date >= '2021-09-01'
  AND DATE_TRUNC('month', d.date) = DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))

  UNION ALL
-- This gives the dates for previous month for which data needs to be loaded
SELECT DISTINCT d.month_start_date as month_start_date
  , d.month_end_date as month_end_date
  , ADD_MONTHS(last_day(d.date, 'month'),+1) as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
  WHERE d.date >= '2021-09-01'
  AND DATE_TRUNC('month', d.date) = DATEADD('month', -1, DATE_TRUNC('month', CURRENT_DATE()))
)

select distinct d.month_start_date as month_start_date
, d.month_end_date as month_end_Date
, d.snapshot_date as as_at_date
, u.city as city
, u.building_ref as building_ref
, sum(i.hard_bookable_nights) as hard_bookable_nights
from prod_repl.cdm_snapshots.agg_unit_economics_monthly_snapshots as i
join get_month_dates as d ON d.snapshot_date = i.snapshot_date
and i.month_date = d.month_start_date
and i.days_in_month = d.month_end_date
join dim_unit as u on i.unit_id = u.id
where i.hard_bookable_nights <> 0
group by 1, 2, 3, 4, 5


------- One time run to load data until August 2021 -------


/*SELECT hold_nights.month_start_date
, hold_nights.month_end_Date
, hold_nights.as_at_date
, hold_nights.city
, hold_nights.building_ref
, sum(hold_nights.hard_bookable_nights) as hard_bookable_nights
FROM building_hold_details_monthly_snapshots as hold_nights
GROUP BY 1, 2, 3, 4,5
*/