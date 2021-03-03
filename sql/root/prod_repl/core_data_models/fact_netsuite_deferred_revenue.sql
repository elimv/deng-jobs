{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

--netsuite accounting periods
WITH accounting_period as (
SELECT DISTINCT
    acp.accounting_period_id,
    acp.name as accounting_period,
    acp.starting::date as acp_start_dt,
    acp.ending::date as acp_end_dt
FROM {{source('netsuite','accounting_periods')}} acp
WHERE 1=1
    and acp._fivetran_deleted = FALSE
    and acp.quarter = 'No'
    and acp.year_0 = 'No'
    and acp.is_adjustment = 'No'
),

--netsuite exchange rates
currency_exchange_rate as (
SELECT DISTINCT
   cer.average_rate
  ,cer.current_rate
  ,cer.from_subsidiary_id
  ,s.full_name as subsidiary
  ,cer.accounting_period_id
FROM {{source('netsuite','consolidated_exchange_rates')}} cer
LEFT JOIN {{source('netsuite','subsidiaries')}} s ON cer.from_subsidiary_id = s.subsidiary_id
WHERE cer.to_subsidiary_id = 1
),

--netsuite units ; BEN reference
units as (
SELECT DISTINCT
  nu.unit_line_id,
  e.entity_id,
  l.location_id,
  try_to_numeric(e.sonder_unit_id)  as unit_id,
  trim(e.full_name) as internal_ref,
  e.building_code   as building_ref,
  l.full_name as location
FROM {{source('netsuite','entity')}} e
LEFT JOIN {{source('netsuite','locations')}} l ON e.location_id = l.location_id
LEFT JOIN (SELECT
             c.customer_id as unit_line_id,
             c.FULL_name as internal_ref_netsuite,
             u.id,
             u.internal_ref
           FROM {{source('netsuite','customers')}} c
           JOIN {{source('flatbook','units')}} u ON c.full_name = u.internal_ref
           WHERE c.sonder_unit_id is not null) nu
        ON try_to_numeric(e.sonder_unit_id) = nu.id
WHERE 1=1
  and e.sonder_unit_id is not null
  and trim(e.sonder_unit_id) <> trim(e.name) --warehouse, floor, lobby, etc
  and unit_id is not null and unit_line_id is not null
),

--netsuite invoice transactions
inquiry_invoice_transactions as (
SELECT
   t.transaction_id
  ,t.tranid as journal_id
  ,t.confirmation_code
  ,t.transaction_type
  ,t.create_date::date as transaction_dt
  ,acp.accounting_period
  ,acp.acp_start_dt
  ,acp.acp_end_dt
  ,i.type_name
  ,try_to_numeric(coalesce(t.ben_inquiry_number,t.sonder_id,ltrim(rtrim(split_part(tl.memo,'|',1))))) as inquiry_id
  ,tl.start_date_line::date as ns_checkin_dt
  ,tl.end_date_line::date as ns_checkout_dt
  ,tl.memo
  ,i.full_name as item
  ,a.accountnumber||' '||a.full_name as account
  ,cer.subsidiary
  ,cur.symbol as currency_code
  ,cur.name as currency
  ,tl.amount_foreign * -1 as amount_local
  ,(tl.amount_foreign * -1) * (coalesce(cer.current_rate,1)) as amount_usd
  ,u.unit_id
  ,u.internal_ref
  ,u.building_ref
  ,u.location
  ,date_trunc('month',ns_checkin_dt) as ns_checkin_month_start
  ,last_day(date_trunc('month',ns_checkin_dt)) as ns_checkin_month_end
  ,date_trunc('month',ns_checkout_dt) as ns_checkout_month_start
  ,last_day(date_trunc('month',ns_checkout_dt)) as ns_checkout_month_end
  ,row_number() over (partition by inquiry_id, tl.memo, ns_checkin_dt order by ns_checkin_dt asc) as tr_month
FROM {{source('netsuite','transactions')}} t
JOIN {{source('netsuite','transaction_lines')}} tl ON t.transaction_id = tl.transaction_id
LEFT JOIN {{source('netsuite','items')}} i ON tl.item_id = i.item_id
JOIN {{source('netsuite','accounts')}} a ON tl.account_id = a.account_id
LEFT JOIN accounting_period acp ON acp.accounting_period_id = t.accounting_period_id
LEFT JOIN {{source('netsuite','currencies')}} cur ON t.currency_id = cur.currency_id
LEFT JOIN units u ON tl.unit_line_id = u.unit_line_id
JOIN currency_exchange_rate cer ON cer.accounting_period_id = acp.accounting_period_id
                                  and  tl.subsidiary_id = cer.from_subsidiary_id
WHERE a.accountnumber in (23300,59040)
  --and t.tranid in ('INV350062')
),

--netsuite min-checkin max-checkout dates
minmax_ns_inquiry_dates as (
SELECT
    transaction_id,
    journal_id,
    confirmation_code,
    inquiry_id,
    min(ns_checkin_dt) as ns_checkin_dt,
    max(ns_checkout_dt) as ns_checkout_dt
FROM inquiry_invoice_transactions
--  WHERE journal_id = 'INV350062'
GROUP BY 1,2,3,4
),

-- for checkin-checkout split over months split to multiple stay_months (Netsuite)
NS_inquiries_split_to_multiple_stay_months as (
SELECT
    transaction_id,
    journal_id,
    confirmation_code,
    inquiry_id,
    ns_checkin_dt,
    ns_checkout_dt,
    month_start_dt,
    last_day(month_start_dt) as month_end_dt,
    datediff('day', ns_checkin_dt, ns_checkout_dt) as ns_booked_days,
    row_number() over (partition by transaction_id, journal_id, confirmation_code, inquiry_id order by month_start_dt asc) as stay_month
FROM minmax_ns_inquiry_dates n
JOIN (SELECT distinct month_start_date as month_start_dt FROM {{ref('dim_date')}}) md ON md.month_start_dt >= date_trunc('month',n.ns_checkin_dt) and md.month_start_dt < n.ns_checkout_dt
--  where journal_id in ('INV350062')
),

--remove cleaning fee
ns_inquiry_amounts_minus_cleaning_fee as (
SELECT
    inquiry_id,
    memo,
    item,
    currency_code,
    sum(amount_local) as amount_local,
    sum(amount_usd) as amount_usd
FROM inquiry_invoice_transactions
WHERE lower(memo) not like '%cleaning%'
GROUP BY 1,2,3,4
),

-- BEN inquiry fields
inquiry_dates_from_BEN as (
SELECT
    parent_inquiry_id,
    inquiry_id,
    table_source,
    final_checkin_dt  as checkin_dt,
    final_checkout_dt as checkout_dt,
    inq_unit_id       as unit_id,
    inq_city_id       as city_id,
    inq_city          as city,
    final_booked_at   as booked_dt,
    max_cancelled_dt  as cancelled_dt,
    booked_days       as length_of_stay,
    days_before_arrival,
    state,
    currency_code,
    case when datediff('day',date_trunc('month',final_checkin_dt),date_trunc('month',final_checkout_dt)) = 0 then 'N' else 'Y' end as to_split,
    to_number(months_between(date_trunc('month',final_checkout_dt),date_trunc('month',final_checkin_dt)) + 1) as acctg_stay_months,
    row_number() over (partition by parent_inquiry_id,inquiry_id,table_source,final_checkin_dt,final_checkout_dt,unit_id,city_id,city,final_booked_at,max_cancelled_dt,state,booked_days,days_before_arrival,currency_code order by updated_at desc) as rn
FROM {{ref('fact_booking_activity')}}
),

-- for checkin-checkout split over months split to multiple stay_months (BEN)
split_BEN_inquiries_to_multiple_stay_months as (
SELECT
    parent_inquiry_id,
    inquiry_id,
    table_source,
    checkin_dt,
    checkout_dt,
    unit_id,
    city_id,
    city,
    booked_dt,
    cancelled_dt,
    length_of_stay,
    days_before_arrival,
    state,
    currency_code,
    month_start_dt,
    last_day(month_start_dt) as month_end_dt,
    row_number() over (partition by parent_inquiry_id, inquiry_id, table_source order by month_start_dt asc) as stay_month
FROM inquiry_dates_from_BEN i
JOIN (SELECT distinct month_start_date as month_start_dt FROM {{ref('dim_date')}}) md ON md.month_start_dt >= date_trunc('month',i.checkin_dt) and md.month_start_dt < i.checkout_dt
WHERE rn = 1
)


SELECT
   inv_t.transaction_id
  ,inv_t.journal_id
  ,inv_t.confirmation_code
  ,inv_t.transaction_type
  ,inv_t.transaction_dt
  ,inv_t.accounting_period
  ,inv_t.acp_start_dt
  ,inv_t.acp_end_dt
  ,inv_t.type_name
  ,inv_t.inquiry_id
  ,inv_t.ns_checkin_dt as tr_ns_checkin_dt
  ,inv_t.ns_checkout_dt as tr_ns_checkout_dt
  ,inv_t.memo
  ,inv_t.item
  ,inv_t.account
  ,inv_t.subsidiary
  ,inv_t.currency_code
  ,inv_t.currency
  ,inv_t.amount_local
  ,inv_t.amount_usd
  ,inv_t.unit_id
  ,inv_t.internal_ref
  ,inv_t.building_ref
  ,inv_t.location
  --,inv_t.tr_month

  ,ns.ns_checkin_dt
  ,ns.ns_checkout_dt
  ,ns.month_start_dt as ns_derived_month_start_dt
  ,ns.ns_booked_days

  ,b.parent_inquiry_id as cdm_parent_inquiry_id
  ,b.inquiry_id        as ben_inquiry_id
  ,b.table_source      as cdm_table_source
  ,b.checkin_dt        as ben_checkin_dt
  ,b.checkout_dt       as ben_checkout_dt
  ,b.unit_id           as ben_unit_id
  ,b.city_id           as ben_city_id
  ,b.city              as ben_city
  ,b.booked_dt         as cdm_booked_dt
  ,b.cancelled_dt      as cdm_cancelled_dt
  ,b.length_of_stay    as cdm_length_of_stay
  ,b.days_before_arrival as cdm_days_before_arrival
  ,b.state             as ben_state
  ,b.currency_code     as ben_currency_code

--  ,b.month_start_dt    as ben_derived_month_start_dt
--  ,b.stay_month        as ben_derived_stay_month
--  ,ia.amount_local
--  ,ia.amount_usd

  ,case when datediff('day', ns.month_start_dt, date_trunc('month', ns.ns_checkin_dt)) = 0 and datediff('day', ns.month_start_dt, date_trunc('month', ns.ns_checkout_dt)) <> 0 then datediff('day', ns.ns_checkin_dt, last_day(ns.month_start_dt))+1 -- checkin date accounting period match then days until month_end
      when datediff('day', ns.month_start_dt, date_trunc('month', ns.ns_checkin_dt)) <> 0 and datediff('day', ns.month_start_dt, date_trunc('month', ns.ns_checkout_dt)) = 0 then datediff('day', ns.month_start_dt, ns.ns_checkout_dt)  -- checkout date accounting period match then days from month start
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 1 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,1))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 2 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,2))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 3 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,3))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 4 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,4))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 5 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,5))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 6 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,6))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 7 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,7))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 8 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,8))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 9 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,9))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 10 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,10))
      when datediff('month', date_trunc('month', ns.ns_checkin_dt),ns.month_start_dt) = 11 then datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,11))
      else datediff('day',ns.month_start_dt,add_months(ns.month_start_dt,12)) end as prorate_booked_days

  ,case when nvl(b.length_of_stay,0) = 0 then 0
        when lower(inv_t.memo) like '%cleaning%' then 1
        else round(prorate_booked_days / b.length_of_stay,4) end as stay_split_ratio
  ,case when lower(inv_t.memo) like '%cleaning%' then inv_t.amount_local else ia.amount_local * stay_split_ratio end as final_amount_local
  ,case when lower(inv_t.memo) like '%cleaning%' then inv_t.amount_usd else ia.amount_usd * stay_split_ratio end as final_amount_usd

/*
  ,i.booked_days
  ,case when datediff('day', md.month_date, date_trunc('month', inv_t.ns_checkin_dt)) = 0 then datediff('day', inv_t.ns_checkin_dt, last_day(md.month_date)) -- checkin date accounting period match then days until month_end
        when datediff('day', md.month_date, date_trunc('month', inv_t.ns_checkin_dt)) <> 0 and datediff('day', md.month_date, date_trunc('month', inv_t.ns_checkout_dt)) = 0 then datediff('day', md.month_date, inv_t.ns_checkout_dt)+1  -- checkout date accounting period match then days from month start
        else datediff('day', inv_t.acp_start_dt, inv_t.acp_end_dt)+1 end as booked_days_acp --mid periods count full month durations
  ,(booked_days_acp/ i.booked_days) as booked_day_acp_ratio
  ,(booked_day_acp_ratio*i.amount_local) as amount_local_tot
  ,(booked_day_acp_ratio*i.amount_usd) as amount_usd_tot
*/
FROM inquiry_invoice_transactions inv_t

LEFT JOIN NS_inquiries_split_to_multiple_stay_months ns ON inv_t.inquiry_id = ns.inquiry_id
     and inv_t.ns_checkin_month_start = ns.month_start_dt
     and inv_t.ns_checkin_month_end = ns.month_end_dt
     and inv_t.ns_checkout_month_start = ns.month_start_dt
     and inv_t.ns_checkout_month_end = ns.month_end_dt

LEFT JOIN split_BEN_inquiries_to_multiple_stay_months b ON inv_t.inquiry_id = b.inquiry_id --and inv_t.tr_month = b.stay_month
         and inv_t.ns_checkin_month_start = b.month_start_dt
     and inv_t.ns_checkin_month_end = b.month_end_dt
     and inv_t.ns_checkout_month_start = b.month_start_dt
     and inv_t.ns_checkout_month_end = b.month_end_dt

LEFT JOIN ns_inquiry_amounts_minus_cleaning_fee ia ON inv_t.inquiry_id = ia.inquiry_id and inv_t.currency_code = ia.currency_code and inv_t.memo = ia.memo and inv_t.item = ia.item
--WHERE inv_t.journal_id in ('INV350062')
ORDER BY inquiry_id desc, item, ns_derived_month_start_dt
