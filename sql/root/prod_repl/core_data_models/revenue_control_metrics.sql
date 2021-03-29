{{
    config(
        materialized='view',
        schema = "staging"
    )
}}


WITH scheduled_payments as
  (select distinct
   coalesce(fx.us_exchange_rate, 1.0) * rp.amount as amount_usd
   ,rri.subject_id as inquiry_id
   from prod_repl.flatbook_public.revenue_receivable_invoices rri
 JOIN (select distinct invoice_id, payment_id from prod_repl.flatbook_public.revenue_payment_invoices where invoice_type = 'Revenue::ReceivableInvoice') rpi ON rri.ID = rpi.invoice_id
 JOIN prod_repl.flatbook_public.revenue_payments rp ON rpi.payment_id = rp.ID AND rp.payment_type_id = 14
 join PROD_REPL.CORE_DATA_MODELS.DIM_CURRENCY fx on rp.updated_at::date = fx.date and rp.currency= fx.currency_code
  where rri.subject_type = 'Inquiry' AND rri.payment_plan_present = 1)
  
--Step 1: Identify Mismatches between BEN and NetSuite Invoices
,NS_Invoice as (
  select
  rc.inquiry_id
  ,booked_at
  ,city
  ,channel
  ,sum(ben_total_usd-sp.amount_usd) as ben_total_usd
  ,sum(ns_total_usd) as ns_total_usd
  ,abs(sum(ben_total_usd-sp.amount_usd)-sum(ns_total_usd)) as abs_diff_usd
  from
(
select 
    concat('https://admin.sonder.com/inquiries/',rc.inquiry_id::integer) as BEN_URL, --1
    rc.inquiry_id,
    booked_at, --2
    city, --3
    channel, --4
    coalesce(fx.us_exchange_rate, 1.0) * sum(rc.ben_total) as ben_total_usd,
    coalesce(fx.us_exchange_rate, 1.0) * sum(rc.ns_total) as ns_total_usd,
    coalesce(fx.us_exchange_rate, 1.0) * abs(sum(rc.ns_total)) as abs_diff_usd
  /*  CASE
        WHEN trim(relocated) = 'true' THEN true
        ELSE false
    END as relocated, --8
    CASE
        WHEN trim(extended) = 'true' THEN true
        ELSE false
    END as extended, --9
    CASE
        WHEN trim(cancelled) = 'true' THEN true
        ELSE false
    END as cancelled, --10
    CASE
        WHEN trim(charges) = 'true' THEN '✅'
        ELSE '-'
    END as charges, --11
    CASE
        WHEN trim(refunds) = 'true' THEN '✅'
        ELSE '-'
    END as refunds --12*/


from  PROD_REPL.CORE_DATA_MODELS.REVENUE_COMPARISON rc
left join PROD_REPL.CORE_DATA_MODELS.DIM_CURRENCY fx on rc.booked_at::date = fx.date and rc.currency_code = fx.currency_code
group by 1, 2, 3, 4,5, fx.us_exchange_rate
order by 2 desc) rc
  left join scheduled_payments sp on rc.inquiry_id = sp.inquiry_id
 -- where rc.inquiry_id =  1415449
   group by 1,2,3,4),

BEN as
(SELECT
 inquiry_id
 ,sum(daily_charge_usd) as BEN_Total_USD
 from PROD_REPL.CORE_DATA_MODELS.FACT_REVENUE_DAILY
 where table_source = 'inquiries'
 and item_type not ilike '%adjustment%'
 and item_type not ilike '%negative%'
 group by 1
),

    -- Removing taxes and channel commisions to ensure only line items that map to revenue recognition accounts are added to the inquiry totals
BEN_recognition as
(SELECT
 frd.inquiry_id
 ,sum(daily_charge_usd) as BEN_Total_USD
 from PROD_REPL.CORE_DATA_MODELS.FACT_REVENUE_DAILY frd
 join PROD_REPL.CORE_DATA_MODELS.FACT_INQUIRY i on frd.inquiry_id = i.inquiry_id and frd.table_source = i.table_source
 where frd.table_source = 'inquiries'
 and item_type not in ('VAT','GST','City','Exempt','County','State','HST','PST','Security Deposits','security deposit')
 and item_type not ilike '%channel%'
 and item_type not ilike '%adjustment%'
 and item_type not ilike '%negative%'
 and i.check_in_dt < current_date -38
 group by 1
),

-- inquiries with no base fee
paid_invoices_with_no_base_fee as
(
SELECT
    inquiry_id,
    sum(case when lower(trim(item_type)) = 'base fee' then 1 else 0 end) as base_fee_count
FROM prod_repl.core_data_models.fact_revenue
WHERE invoice_state = 'paid'
GROUP BY 1
),

-- Step 2: Identify Mismatches betwween NetSuite Invoices and NetSuite Journals for Revenue Recognition
  account_period AS
(
 SELECT DISTINCT acp.accounting_period_id
 ,acp.starting
 ,acp.ending
 ,acp.name  as period
 FROM PROD_REPL.NETSUITE_PUBLIC.ACCOUNTING_PERIODS acp
    WHERE acp._fivetran_deleted = FALSE
    AND acp.quarter = 'No'
    AND acp.year_0 = 'No'
    AND acp.is_adjustment = 'No'
)

  ,NS_journal as (
SELECT
    try_to_numeric(coalesce(t.BEN_inquiry_number, t.sonder_id,ltrim(rtrim(split_part(tl.memo,'|',1))))) as inquiry_id,
    sum(tl.AMOUNT_FOREIGN*-1) AS NS_Total
   ,sum(tl.AMOUNT_FOREIGN*-1*coalesce(cer.current_rate,1)) AS total_USD

  FROM PROD_REPL.NETSUITE_PUBLIC.TRANSACTIONS t
   JOIN PROD_REPL.NETSUITE_PUBLIC.TRANSACTION_LINES tl on t.transaction_id = tl.transaction_id
  join account_period ap on t.accounting_period_id = ap.accounting_period_id
  join PROD_REPL.NETSUITE_PUBLIC.ACCOUNTS a on tl.account_id = a.account_id
  LEFT JOIN PROD_REPL.NETSUITE_PUBLIC.CURRENCIES cur on cur.currency_id = T.currency_id
   JOIN (select distinct average_rate, current_rate, from_subsidiary_id, accounting_period_id from PROD_REPL.NETSUITE_PUBLIC.CONSOLIDATED_EXCHANGE_RATES where to_subsidiary_id = 1) cer ON ap.ACCOUNTING_PERIOD_ID = cer.ACCOUNTING_PERIOD_ID
                           AND tl.SUBSIDIARY_ID = cer.from_SUBSIDIARY_ID
  WHERE (transaction_type = 'Journal'
         and accountnumber in (41310/*cleaning rev*/
                               ,41320/*incidental rev*/
                               ,41330/*base fee*/
                               ,41380/*member discounts*/
                               ,41381/*los discounts*/
                               ,41382/*hospitality discounts*/
                               ,41383/*price match*/)
         and right(period,4) in ('2020', '2021')
         and tl.memo not ilike '%Taxes%')
  GROUP BY 1),

-- Step 3: Identify Mismatches between NetSuite Journals for Revenue Recognition and NetSuite Payments
payments as (
select
i.inquiry_id
--    ,tk.link_type
,sum(tl.amount*c.us_exchange_rate) as amount_usd
from PROD_REPL.NETSUITE_PUBLIC.TRANSACTIONS t
join PROD_REPL.NETSUITE_PUBLIC.TRANSACTION_LINES tl on t.transaction_id = tl.transaction_id
    left join PROD_REPL.NETSUITE_PUBLIC.TRANSACTION_LINKS tk on t.transaction_id = tk.original_transaction_id
    join PROD_REPL.CORE_DATA_MODELS.FACT_INQUIRY_ADJUSTMENT i on i.inquiry_id = coalesce(try_to_number(t.sonder_id),try_to_number(split_part(t.memo,'|',3)),try_to_number(split_part(t.memo,'|',4)),try_to_number(split_part(t.memo,'|',5))) and i.table_source = 'inquiries'
    join PROD_REPL.CORE_DATA_MODELS.DIM_CURRENCY c on i.currency_code = c.currency_code and to_date(i.check_in_dt) = to_date(c.date)
where transaction_type = 'Payment'
and amount > 0
group by 1),

refunds as (
select
i.inquiry_id
,sum(tl.amount*c.us_exchange_rate) as amount_usd
from PROD_REPL.NETSUITE_PUBLIC.TRANSACTIONS t
join PROD_REPL.NETSUITE_PUBLIC.TRANSACTION_LINES tl on t.transaction_id = tl.transaction_id
        join PROD_REPL.CORE_DATA_MODELS.FACT_INQUIRY_ADJUSTMENT i on i.inquiry_id = coalesce(try_to_number(t.sonder_id),try_to_number(split_part(t.memo,'|',3)),try_to_number(split_part(t.memo,'|',4)),try_to_number(split_part(t.memo,'|',5))) and i.table_source = 'inquiries'
    join PROD_REPL.CORE_DATA_MODELS.DIM_CURRENCY c on i.currency_code = c.currency_code and to_date(i.check_in_dt) = to_date(c.date)
where transaction_type = 'Customer Refund'
and amount > 0
group by 1),

--Step 4: Find Root Cause for Discrepancies
 audits as (
 select *
   from PROD_REPL.FLATBOOK.AUDITS
   where auditable_type = 'Inquiry'
   and audited_changes ilike '%status%booked%'
 and user_id is not null),

  NS_integration as(
  select distinct
  try_to_number(sonder_id) as inquiry_id
    ,integration_endpoint_id
    ,message
    from PROD_REPL.NETSUITE_PUBLIC.INTEGRATION_ERROR_LOG
  ),

   split_stay_relo as
  (select * from
  (select
  parent_inquiry_id
  ,fia.inquiry_id
  ,fia.check_in_dt
  ,fia.check_out_dt
   ,unit_id
  ,lag(fia.inquiry_id) over (partition by parent_inquiry_id order by unit_id) as relo_inquiry
  ,lag(fia.check_in_dt) over (partition by parent_inquiry_id order by unit_id) as relo_checkin
  ,lag(fia.check_out_dt) over (partition by parent_inquiry_id order by unit_id) as relo_checkout
   ,lag(unit_id) over (partition by parent_inquiry_id order by unit_id) as relo_unit
   ,case 
   when fia.check_in_dt = relo_checkin and fia.check_out_dt = relo_checkout then '(C8) Inter-Stay Relocation Errors - Split Party'
   else '(C9) Inter-Stay Relocation Errors - Split Stay' end as ss_type
  from PROD_REPL.CORE_DATA_MODELS.FACT_INQUIRY_ADJUSTMENT fia
  join PROD_REPL.CORE_DATA_MODELS.FACT_INQUIRY i on fia.inquiry_id = i.inquiry_id and fia.table_source = i.table_source
  where fia.state = 'booked'
  and fia.table_source = 'inquiries'
  order by parent_inquiry_id desc)
  where relo_inquiry is not null
  and parent_inquiry_id <> inquiry_id 
   and parent_inquiry_id <> relo_inquiry),

    ns_date_errors as(
  select distinct try_to_numeric(coalesce(t.BEN_inquiry_number, t.sonder_id)) as inquiry_id, t.start_date, min(tl.start_date_line) as start_date_line from
  PROD_REPL.NETSUITE_PUBLIC.TRANSACTIONS t
   JOIN PROD_REPL.NETSUITE_PUBLIC.TRANSACTION_LINES tl on t.transaction_id = tl.transaction_id
  join PROD_REPL.NETSUITE_PUBLIC.ACCOUNTS a on tl.account_id = a.account_id
  where t.transaction_type = 'Invoice'
    group by 1,2
  having  t.start_date>min(tl.start_date_line)),

  booking_without_initial_quote as (
  select res.inq_id as inquiry_id
, ires.booked_at
, rli2.description
, rli2.notes
, rli2.currency
, rli2.total_amount
from ( select
  i.id inq_id
, rri.id inv_id
, sum(CASE WHEN rli.line_item_type_id = 1 THEN rli.total_amount ELSE 0 END) as base_fee
from PROD_REPL.FLATBOOK_PUBLIC.INQUIRIES i
join PROD_REPL.FLATBOOK_PUBLIC.REVENUE_RECEIVABLE_INVOICES rri on rri.subject_id = i.id
join PROD_REPL.FLATBOOK_PUBLIC.REVENUE_LINE_ITEMS rli on rri.id = rli.invoice_id
where
--   i.booked_at > '2020-10-01'
--  and i.id in ('1257844','1258737', '1093390')
    rri.state = 'paid'
  and rri.created_at = (
             select min(rri2.created_at)
                from PROD_REPL.FLATBOOK_PUBLIC.REVENUE_RECEIVABLE_INVOICES rri2
                where rri2.subject_id = i.id and rri2.state = 'paid')
group by i.id, rri.id ) as res

join PROD_REPL.FLATBOOK_PUBLIC.INQUIRIES ires on ires.id = res.inq_id
join PROD_REPL.FLATBOOK_PUBLIC.REVENUE_RECEIVABLE_INVOICES rri2 on rri2.id = res.inv_id
join PROD_REPL.FLATBOOK_PUBLIC.REVENUE_LINE_ITEMS rli2 on rri2.id = rli2.invoice_id

where res.base_fee = 0
 and rli2.line_item_type_id = 19
order by ires.booked_at desc),

manual_relos as
(select
i.id as inquiry_id
, i.state
, i.booked_at
, i.check_in_time
, ( case
    when i.booked_at <= i.check_in_time then 'Pre-Stay'
    else 'Intra-stay' end ) as Relo_Time
, i.referring_inquiry_id Orig_id
, concat(usr.first_name, ' ', usr.last_name) as CGS_agent
, c.name
, u1.internal_ref relo_unit
, u2.internal_ref orig_unit
, ( case
    when b1.internal_ref = b2.internal_ref then 'Same Building'
    else 'CHANGE BUILDING' end ) as Relo_Building
, ( case
    when b1.internal_ref = b2.internal_ref then ''
    else (
        case
        when bgc1.status = 'A' then (
            case
            when bgc2.status = 'A' then 'Both w/ bgc'
            else 'NEW WITH BGC'
            end )
        else 'New w/out bgc'
        end )
    end ) as BCG_status
from PROD_REPL.FLATBOOK_PUBLIC.INQUIRIES i
left join PROD_REPL.FLATBOOK_PUBLIC.RELOCATION_REQUESTS rr on i.referring_inquiry_id = rr.original_inquiry_id
join PROD_REPL.FLATBOOK_PUBLIC.USERS usr on rr.user_id = usr.id
join PROD_REPL.FLATBOOK_PUBLIC.UNITS u1 on u1.id = i.unit_id
join PROD_REPL.FLATBOOK_PUBLIC.BUILDINGS b1 on b1.id = u1.building_id
left join PROD_REPL.FLATBOOK_PUBLIC.TAS_BGC_SETTINGS bgc1 on b1.id = bgc1.building_id
join PROD_REPL.FLATBOOK_PUBLIC.CITIES c on c.id = u1.city_id
join PROD_REPL.FLATBOOK_PUBLIC.INQUIRIES irelo on i.referring_inquiry_id = irelo.id
join PROD_REPL.FLATBOOK_PUBLIC.UNITS u2 on u2.id = irelo.unit_id
join PROD_REPL.FLATBOOK_PUBLIC.BUILDINGS b2 on b2.id = u2.building_id
left join PROD_REPL.FLATBOOK_PUBLIC.TAS_BGC_SETTINGS bgc2 on b2.id = bgc2.building_id
where i.referring_inquiry_id is not null
and i.state = 'booked'
--and i.booked_at >= '2020-10-01'
and rr.state <> 'completed'
order by booked_at desc),

date_alteration as (
select
  *
  from PROD_REPL.FLATBOOK.BOOKING_MODIFICATIONS
  where creator_id is null
  and (type ilike '%extension' or type ilike '%reduction')
)

--cleaning_fee_mismatch as (
--),

-- Step 5: Put it all together.  Use steps 1-3 to get comprehensive list of errors, then left join inquiry_ids to step 4 in order to assign a root cause to each discrepant inquiry_id
  select distinct
     BEN.inquiry_id
    , FIA.parent_inquiry_id
    , mr.relo_unit
    , coalesce(try_to_number(mr.orig_unit), try_to_number(i.unit_id)) as original_unit
    , fia.state
    , to_date(i.booked_at) as booked_at
    ,date_trunc('month', fia.final_booked_at) as booked_month
  --  ,api.message as netsuite_error_message
    --,concat(u.first_name, ' ', u.last_name) as cgs_agent
    , i.check_in_dt
    , fia.final_check_in_dt
    , i.check_out_dt
    , fia.final_check_out_dt
    , coalesce(NSI.ben_total_usd, BEN.BEN_Total_USD) as BEN_Total_USD
    , coalesce(NSI.NS_Total_USD, NSJ.total_usd,0) as NS_Total_USD
    , round(coalesce(p.amount_usd - r.amount_usd,0),2) as payment
    , round(coalesce(NSI.ben_total_usd, BEN.BEN_Total_USD)-coalesce(NSI.NS_Total_USD, NSJ.total_usd,0),2) as difference
    , coalesce(BR.BEN_Total_USD,0) as BEN_Recognition_USD
    , coalesce(NSJ.total_usd,0) as NS_recognized_amount_usd
    , coalesce(BR.BEN_Total_USD,0) - coalesce(NSJ.total_usd,0) as recognition_difference
    ,lower(i.rental_site_name) as channel
    , CASE WHEN
       fia.inquiry_id <> fia.parent_inquiry_id then true
       else false
       end as relocated
    , rr.source_type as relocation_initiated_by
    , concat(rr.reason, '-',rr.reason_details) as relocation_reason
    , rr.source_tool as relocation_tool
    , CASE WHEN
        bm.source_inquiry_id is not null then true
       else false
       end as date_alteration
    , CASE WHEN
      i.state = 'dead' then true
       else false
       end as cancelled
    ,CASE WHEN
    abs(round(coalesce(NSI.ben_total_usd, BEN.BEN_Total_USD)-coalesce(NSI.NS_Total_USD,0),2)) < 3.1
    and (abs(coalesce(BR.BEN_Total_USD,0) - coalesce(NSJ.total_usd,0)) < 3.1) then 'no errors'
    WHEN ssr.inquiry_id is not null then ssr.ss_type
    WHEN fia.inquiry_id <> fia.parent_inquiry_id and rr.reason_details ilike '%double%' then '(C3) Pre-Stay Relocation Errors - Double Booking'
    WHEN fia.inquiry_id <> fia.parent_inquiry_id and fia.check_in_dt = fia.final_check_in_dt and rr.source_type = 'sonder' then '(C5) Pre-Stay Relocation Errors - Sonder Initiated'
    WHEN fia.inquiry_id <> fia.parent_inquiry_id and fia.check_in_dt = fia.final_check_in_dt then '(C4) Pre-Stay Relocation Errors - Initiation UnKnown'
    WHEN fia.inquiry_id <> fia.parent_inquiry_id and fia.check_in_dt <> fia.final_check_in_dt and rr.source_type = 'sonder' then '(C7) Inter-Stay Relocation Errors - Sonder Initiated'
    WHEN fia.inquiry_id <> fia.parent_inquiry_id and fia.check_in_dt <> fia.final_check_in_dt then '(C6) Inter-Stay Relocation Errors - Initiation UnKnown'
    WHEN mr.inquiry_id is not null then '(C1) Manual Bookings: Manual relocation'
    WHEN a.auditable_id is not null and pibf.base_fee_count = 0 then '(B1a) No BaseFee Manually set to "booked" '
    WHEN a.auditable_id is not null and pibf.base_fee_count <> 0 then '(B1) Booking Manually set to "booked" '
    WHEN nde.inquiry_id is not null then '(E2) Wrong Dates in NetSuite and Revenue Recognition for Incorrect Period'
    WHEN BM.source_inquiry_id is not null then '(E1) Date Alteration Not Processed Correctly'
    WHEN api.inquiry_id is not null then '(M2) NetSuite Integration Error'
    WHEN biq.inquiry_id is not null and (biq.description ilike '%split%' or biq.notes ilike '%split%') then '(A1) Manual Split Payments'
    WHEN biq.inquiry_id is not null then '(A2) Manual charge other than original quote charge'
    WHEN NSI.inquiry_id is null then '(M1) Paid inquiry missing Invoice'
    WHEN p.inquiry_id is not null and i.state = 'dead' then '(F1) Payments in Stripe/NetSuite Against Dead Parent Inquiry'
    WHEN i.state = 'dead' then '(H1) Cancellation Not Processed Correctly'
    ELSE 'unknown'
    end as scenario
  ,CASE WHEN
   abs(round(coalesce(NSI.ben_total_usd, BEN.BEN_Total_USD)-coalesce(NSI.NS_Total_USD,0),2)) < 3.1
   and (abs(coalesce(BR.BEN_Total_USD,0) - coalesce(NSJ.total_usd,0)) < 3.1) then 'no errors'
   WHEN (abs_diff_usd > 0.02 or NSI.inquiry_id is null) then '(2) BEN to NetSuite'
   WHEN abs(BR.BEN_Total_USD - coalesce(NSJ.total_usd,0)) > 3.1 and i.check_in_dt < current_date - 38 then '(3) Revenue Recognition'
   WHEN abs(round(BEN.BEN_Total_USD-round(coalesce(p.amount_usd - r.amount_usd,0)))) > 3.1 then '(4) Payment Accuracy'
   ELSE 'no errors'
   END as funnel_step
    from BEN
    left join BEN_recognition br on BEN.inquiry_id = BR.inquiry_id
    join PROD_REPL.CORE_DATA_MODELS.FACT_INQUIRY_ADJUSTMENT FIA on BEN.inquiry_id = FIA.inquiry_id
    join PROD_REPL.CORE_DATA_MODELS.FACT_INQUIRY I on BEN.inquiry_id = I.inquiry_id and I.table_source = 'inquiries'
    left join date_alteration BM on BM.source_inquiry_id = FIA.inquiry_id
    left join PROD_REPL.FLATBOOK.RELOCATION_REQUESTS rr on rr.original_inquiry_id = BEN.inquiry_id
    left join NS_Invoice NSI on NSI.inquiry_id = BEN.inquiry_id
    left join NS_Journal NSJ on NSJ.inquiry_id = BEN.inquiry_id
    left join payments p on p.inquiry_id = BEN.inquiry_id
    left join refunds r on r.inquiry_id = BEN.inquiry_id
    left join audits a on a.auditable_id = BEN.inquiry_id
    left join PROD_REPL.FLATBOOK.USERS u on u.id = a.user_id
    left join NS_Integration api on api.inquiry_id = BEN.inquiry_id
    left join split_stay_relo ssr on ssr.inquiry_id = BEN.inquiry_id
    left join ns_date_errors nde on nde.inquiry_id = BEN.inquiry_id
    left join booking_without_initial_quote biq on biq.inquiry_id = BEN.inquiry_id
    left join manual_relos mr on mr.inquiry_id = BEN.inquiry_id
    left join paid_invoices_with_no_base_fee pibf on pibf.inquiry_id = BEN.inquiry_id
      where FIA.table_source = 'inquiries'
      and abs(round(coalesce(NSI.ben_total_usd, BEN.BEN_Total_USD))) > .5
      and i.booked_at is not null
      and i.booked_at < current_date - 1
      and i.booked_at > '2020-01-01'