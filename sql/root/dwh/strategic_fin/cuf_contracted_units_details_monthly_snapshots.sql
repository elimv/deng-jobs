{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='as_at_date'
    )
}}

-- CTE to get the snapshot date for previous month
/*
WITH get_month_dates AS (
SELECT DISTINCT d.month_end_date as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
WHERE DATE_TRUNC('month',d.date) = DATEADD('month', -1, DATE_TRUNC('month',current_date()))
)


SELECT DISTINCT u.deal_id
, u.city
, CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, deals.title
, deals.status
, deals.num_units_deal as num_of_units
, to_date(deals.LEASE_COMMENCEMENT_DATE) as LEASE_COMMENCEMENT_DATE
, to_date(deals.WON_TIME) as PROJECTED_STAGE_DATE
, to_date(deals.STAGE_CHANGE_TIME) as STAGE_DATE
, to_date(deals.WON_TIME) as WON_DATE
, DATE_TRUNC('month',to_date(deals.WON_TIME)) as month_signed
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
where (d.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
group by u.deal_id
        , u.city
        , PRODUCT
        , deals.title
        , deals.status
        , deals.num_units_deal
        , deals.LEASE_COMMENCEMENT_DATE
        , deals.WON_TIME
        , deals.STAGE_CHANGE_TIME
        , d.snapshot_date

*/
------------------------------------------------- One time update ran using below query ------------------------------------------

-- CTE to get the snapshot date for previous month

WITH get_month_dates AS (
SELECT DISTINCT d.month_end_date as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
WHERE DATE_TRUNC('month',d.date)  <= DATEADD('month', -1, DATE_TRUNC('month',current_date()))
and d.month_end_date >= '2020-10-31'
)

-- CTE to get the contracted units for each month
-- CTE to get the contracted units for each month
SELECT DISTINCT u.deal_id
, u.city
, CASE WHEN u.PROPERTY_TYPE = 'hotel' THEN 'Hotel' ELSE 'MF' END as PRODUCT
, deals.title
, deals.status
, TO_DATE(DATE_TRUNC('month',d.snapshot_date)) as month_start_date
, d.snapshot_date as month_end_date
, d.snapshot_date as as_at_date
, deals.num_units_deal as num_of_units_in_deal
, to_date(deals.LEASE_COMMENCEMENT_DATE) as LEASE_COMMENCEMENT_DATE
, to_date(deals.WON_TIME) as PROJECTED_STAGE_DATE
, to_date(deals.STAGE_CHANGE_TIME) as STAGE_DATE
, to_date(deals.WON_TIME) as WON_DATE
, count(distinct u.id) as contracted_units
from prod_repl.cdm_snapshots.dim_unit_snapshots u
join get_month_dates d on d.snapshot_date = u.snapshot_date
join prod_repl.core_data_models.dim_deal deals on u.deal_id = deals.deal_id
where (d.snapshot_date between SIGN_DATE and (CONVERT_TIMEZONE('UTC', u.timezone, u.bookable_at::timestamp_ntz)::date)) or
((d.snapshot_date between SIGN_DATE and AVAILABILITY_START_DATE) and (d.snapshot_date between SIGN_DATE and APPROX_DEAD_DATE))
group by u.deal_id
        , u.city
        , PRODUCT
        , deals.title
        , deals.status
        , d.snapshot_date
        , deals.num_units_deal
        , deals.LEASE_COMMENCEMENT_DATE
        , deals.WON_TIME
        , deals.STAGE_CHANGE_TIME

-------------------------------------------------------- One time update query ends here ----------------------------------------------------