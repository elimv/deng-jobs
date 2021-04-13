{{
    config(
        materialized='table',
        schema = "staging"
    )
}}

WITH reporting_date_range as (
SELECT ns_derived_month_start_dt as month_start_dt
FROM {{ref('fact_netsuite_deferred_revenue')}}
WHERE ns_derived_month_start_dt between to_date('2020-01-01') and to_date('2023-12-31') --01/2020 to 12/2023
--dynamic date range not followed here since LoVs translates to column names
),

display_dates as (
SELECT distinct
    ns_derived_month_start_dt,
    to_char(month(ns_derived_month_start_dt)||'-'||year(ns_derived_month_start_dt)) as month_year_num,
    to_char(case when month(ns_derived_month_start_dt) = 1 then 'JAN'
                 when month(ns_derived_month_start_dt) = 2 then 'FEB'
                 when month(ns_derived_month_start_dt) = 3 then 'MAR'
                 when month(ns_derived_month_start_dt) = 4 then 'APR'
                 when month(ns_derived_month_start_dt) = 5 then 'MAY'
                 when month(ns_derived_month_start_dt) = 6 then 'JUN'
                 when month(ns_derived_month_start_dt) = 7 then 'JUL'
                 when month(ns_derived_month_start_dt) = 8 then 'AUG'
                 when month(ns_derived_month_start_dt) = 9 then 'SEP'
                 when month(ns_derived_month_start_dt) = 10 then 'OCT'
                 when month(ns_derived_month_start_dt) = 11 then 'NOV'
                 when month(ns_derived_month_start_dt) = 12 then 'DEC' end
                 ||'_'||
                 trim(to_char(year(ns_derived_month_start_dt)))) as month_year_txt
FROM {{ref('fact_netsuite_deferred_revenue')}}
WHERE ns_derived_month_start_dt in (SELECT month_start_dt
                                    FROM reporting_date_range)
ORDER BY 1
),

columns_to_report as (
SELECT
    transaction_id          as internal_id,
    transaction_dt          as date,
    inquiry_id              as sonder_id,
    ben_inquiry_id          as ben_inquiry_number,
    ben_checkin_dt          as ben_checkin_dt,
    ben_checkout_dt         as ben_checkout_dt,
    cdm_parent_inquiry_id   as ben_parent_inquiry_derived,
    confirmation_code,
    accounting_period,
    transaction_type        as type,
    journal_id              as document_number,
    subsidiary,
    channel                 as company_name,
    account,
    location,
    memo,
    item,
    currency,
    amount_local            as foreign_amount,
    amount_usd              as amount,
    internal_ref            as name,
    coalesce(tr_ns_checkin_dt, ns_checkin_dt) as start_date,
    coalesce(tr_ns_checkout_dt, ns_checkout_dt) as end_date,
    rev_rec_rule            as revenue_recognition_rule,
    ben_state               as state,
    ns_booked_days          as booked_days,

    case when datediff('day', nvl(tr_ns_checkin_dt,current_date), nvl(tr_ns_checkout_dt,current_date)) = 0 then 0
            else prorate_booked_days end as booked_days_part,
            
    n.ns_derived_month_start_dt as month_start_dt,
    month_year_txt          as month_year,
    stay_split_ratio,
    amount_local            as final_amount_local,
    amount_usd              as final_amount_usd,
    amount_local
FROM {{ref('fact_netsuite_deferred_revenue')}} n
LEFT JOIN display_dates dd ON n.ns_derived_month_start_dt = dd.ns_derived_month_start_dt
WHERE n.ns_derived_month_start_dt in (SELECT month_start_dt
                                    FROM reporting_date_range)
      and lower(n.item) not like 'tax%'
)

SELECT *
FROM columns_to_report
 PIVOT( avg(amount_local) FOR month_year in (
   'JAN_2020','FEB_2020','MAR_2020','APR_2020','MAY_2020','JUN_2020','JUL_2020','AUG_2020','SEP_2020','OCT_2020','NOV_2020','DEC_2020',
   'JAN_2021','FEB_2021','MAR_2021','APR_2021','MAY_2021','JUN_2021','JUL_2021','AUG_2021','SEP_2021','OCT_2021','NOV_2021','DEC_2021',
   'JAN_2022','FEB_2022','MAR_2022','APR_2022','MAY_2022','JUN_2022','JUL_2022','AUG_2022','SEP_2022','OCT_2022','NOV_2022','DEC_2022',
   'JAN_2023','FEB_2023','MAR_2023','APR_2023','MAY_2023','JUN_2023','JUL_2023','AUG_2023','SEP_2023','OCT_2023','NOV_2023','DEC_2023'
 ))
 as p ( internal_id,
        date,
        sonder_id,
        ben_inquiry_number,
        ben_checkin_dt,
        ben_checkout_dt,
        ben_parent_inquiry_derived,
        confirmation_code,
        accounting_period,
        type,
        document_number,
        subsidiary,
        company_name,
        account,
        location,
        memo,
        item,
        currency,
        foreign_amount,
        amount,
        name,
        start_date,
        end_date,
        revenue_recognition_rule,
        state,
        booked_days,
        booked_days_part,
        month_start_dt,
        --month_year,
        stay_split_ratio,
        final_amount_local,
        final_amount_usd,
       jan_2020,feb_2020,mar_2020,apr_2020,may_2020,jun_2020,jul_2020,aug_2020,sep_2020,oct_2020,nov_2020,dec_2020,
       jan_2021,feb_2021,mar_2021,apr_2021,may_2021,jun_2021,jul_2021,aug_2021,sep_2021,oct_2021,nov_2021,dec_2021,
       jan_2022,feb_2022,mar_2022,apr_2022,may_2022,jun_2022,jul_2022,aug_2022,sep_2022,oct_2022,nov_2022,dec_2022,
       jan_2023,feb_2023,mar_2023,apr_2023,may_2023,jun_2023,jul_2023,aug_2023,sep_2023,oct_2023,nov_2023,dec_2023 )

ORDER BY month_start_dt desc