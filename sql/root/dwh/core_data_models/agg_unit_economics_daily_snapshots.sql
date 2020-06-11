{{config(materialized='table')}}

WITH fact_uet_buckets as
(
SELECT
  inquiry_id,
  unit_id,
  to_date(date_stay) as date_stay,
  tx_type,
  table_source,
  case when lower(tx_type) = 'revenue' and trim(lower(subcategory)) in ('promotional discount','base fee','price match','short term','length of stay discount','relocation','lease inquiry','oustanding bill','corporate lease revenue','student lease revenue','additional charge - other - leasing','base fee','discount','corporate housing - leasing - incidental','refund - offsetting revenue - leasing','student leasing - partnership - incidental revenue','student long term - leasing - incidental','corporate','voucher','rent') then 'net_rev'
       when lower(tx_type) = 'revenue' and trim(lower(subcategory)) ilike ('%cleaning%') then 'cleaning_rev'
       when trim(lower(subcategory)) in ('cancellation revenue') then 'cancel_rev'
       when lower(tx_type) = 'expense' and trim(lower(subcategory)) in ('channel commission','channel transaction fee (long term)', 'channel transaction fee') then 'commission_rev'
       when lower(tx_type) = 'revenue' and trim(lower(subcategory)) in ('other fee','eci/lco fee','food and beverage','other','damage','additional charge - towels/linens','corporate housing - leasing - pet fee','corporate housing - partnership - parking revenue','additional charge - damages - unit','additional charge - damages - building','additional charge - lost keys','corporate housing - leasing - parking','credit card - chargebacks','student leasing - leasing - pet fee','additional charge - damages - furniture & fixture','additional charge - shipping','others','parking','utilities') then 'incidental_rev'
       when lower(tx_type) = 'revenue' and (trim(lower(subcategory)) like ('%corporate%') or trim(lower(subcategory)) like ('%leasing%') or trim(lower(subcategory)) like ('%lease%')) and trim(subcategory) not ilike '%cleaning%' then 'net_rev'
       when lower(tx_type) = 'revenue' and (trim(lower(subcategory)) like ('%additional charge%')) then 'incidental_rev' 
       when trim(lower(subcategory)) = 'cancellation voucher' then 'cancellation_voucher'
       when lower(tx_type) = 'expense' and (trim(lower(subcategory)) in ('member discount','hospitality discount')) then 'discounts' 
       when trim(lower(subcategory)) in ('adjustment','negative revenue') then 'adjustments' end uet_bucket,
  amount_usd
FROM {{ref('fact_unit_economic_transactions')}}
),

ue_financials as
(
SELECT DISTINCT
      ue_trx.unit_id
    , ue_trx.date_stay
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.uet_bucket not in ('cancel_rev', 'cancellation_voucher') then coalesce(ue_trx.amount_usd,0) end) as total_rev

    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'net_rev' then coalesce(ue_trx.amount_usd,0) end) as str_net
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'cleaning_rev' then coalesce(ue_trx.amount_usd,0) end) as str_cleaning
    , sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'cancel_rev' then coalesce(ue_trx.amount_usd,0) end) as str_cancelled_stay
    , sum(case when lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'commission_rev' then coalesce(ue_trx.amount_usd,0) end) as str_channel_commission
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'incidental_rev'  then coalesce(ue_trx.amount_usd,0) end) as str_incidentals
    , sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'cancellation_voucher'  then coalesce(ue_trx.amount_usd,0) end) as str_cancellation_voucher_stay
    , sum(case when lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'discounts'  then coalesce(ue_trx.amount_usd,0) end) as str_discounts
    , sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and inquiry_type <> 'CorporateInquiry' and ue_trx.uet_bucket = 'adjustments'  then coalesce(ue_trx.amount_usd,0) end) as str_adjustments
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'net_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'net_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'net_rev')) then coalesce(ue_trx.amount_usd,0) end) as ltr_net
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cleaning_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cleaning_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'cleaning_rev')) then coalesce(ue_trx.amount_usd,0) end) as ltr_cleaning
    , sum(case when  ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancel_rev')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancel_rev')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'cancel_rev')) then coalesce(ue_trx.amount_usd,0) end) as ltr_cancelled_stay
    , sum(case when ((lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'commission_rev')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'commission_rev')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'commission_rev')) then coalesce(ue_trx.amount_usd,0) end) as ltr_channel_commission
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'incidental_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'incidental_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'incidental_rev')) then coalesce(ue_trx.amount_usd,0) end) as ltr_incidentals
    , sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'cancellation_voucher')) then coalesce(ue_trx.amount_usd,0) end) as ltr_cancellation_voucher_stay
    , sum(case when ((lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'discounts')) then coalesce(ue_trx.amount_usd,0) end) as ltr_discounts
    , sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'adjustments')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'adjustments')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or inquiry_type = 'CorporateInquiry') and ue_trx.uet_bucket = 'adjustments')) then coalesce(ue_trx.amount_usd,0) end) as ltr_adjustments
FROM fact_uet_buckets ue_trx
LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ref('dim_unit')}}) u ON u.id = ue_trx.unit_id
LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type FROM {{ref('fact_inquiry')}}) i on i.inquiry_id=ue_trx.inquiry_id and i.table_source=ue_trx.table_source
GROUP BY 1,2
),

ue_cancel_stay as
(SELECT
 ue_trx.unit_id
 , to_date(ue_trx.date) as date
 ,sum(case when ue_trx.table_source = 'inquiries' and (corporate_sales_booking = FALSE or inquiry_type = 'CorporateInquiry') and trim(lower(subcategory)) = 'cancellation revenue' then coalesce(amount_usd,0) else 0 end) as str_cancelled
 ,sum(case when ue_trx.table_source = 'lease_inquiries' or corporate_sales_booking = TRUE and trim(lower(subcategory)) = 'cancellation revenue' then coalesce(amount_usd,0) else 0 end) as ltr_cancelled
 ,sum(case when ue_trx.table_source = 'inquiries' and (corporate_sales_booking = FALSE or inquiry_type = 'CorporateInquiry') and trim(lower(subcategory)) = 'cancellation voucher' then coalesce(amount_usd,0) else 0 end) as str_cancellation_voucher
 ,sum(case when ue_trx.table_source = 'lease_inquiries' or corporate_sales_booking = TRUE and trim(lower(subcategory)) = 'cancellation voucher' then coalesce(amount_usd,0) else 0 end) as ltr_cancellation_voucher
 FROM {{ref('fact_unit_economic_transactions')}} ue_trx
 LEFT JOIN (SELECT id, corporate_sales_booking FROM prod_repl.flatbook.units) u ON u.id = ue_trx.unit_id
 LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type FROM {{ref('fact_inquiry')}}) i on i.inquiry_id=ue_trx.inquiry_id and i.table_source=ue_trx.table_source
 WHERE ue_trx.subcategory in ('cancellation revenue', 'cancellation voucher')  
GROUP BY 1,2
)

SELECT DISTINCT
   concat(uc.unit_id, uc.date) as primary_key
  ,uc.unit_id
  ,uc.date
  ,uc.days_on_str
  ,uc.date_status
    ,uc.date_status_derived
    ,uc.table_source
    ,uc.date_status_id
    ,sum(coalesce(f.total_rev,0))+sum(coalesce(c.str_cancelled,0))+sum(coalesce(c.ltr_cancelled,0))+sum(coalesce(c.str_cancellation_voucher,0))+sum(coalesce(c.ltr_cancellation_voucher,0)) as total_rev
    ,sum(f.str_net) as str_net
    ,sum(f.str_cleaning) as str_cleaning
    ,sum(f.str_cancelled_stay) as str_cancelled_stay
    ,sum(f.str_channel_commission) as str_channel_commission
    ,sum(f.str_incidentals) as str_incidentals
    ,sum(f.str_cancellation_voucher_stay) as str_cancellation_voucher_stay
    ,sum(f.str_discounts) as str_discounts
    ,sum(f.str_adjustments) as str_adjustments
    ,sum(f.ltr_net) as ltr_net
    ,sum(f.ltr_cleaning) as ltr_cleaning
    ,sum(f.ltr_cancelled_stay) as ltr_cancelled_stay
    ,sum(f.ltr_channel_commission) as ltr_channel_commission
    ,sum(f.ltr_incidentals) as ltr_incidentals
    ,sum(f.ltr_cancellation_voucher_stay) as ltr_cancellation_voucher_stay
    ,sum(f.ltr_discounts) as ltr_discounts
    ,sum(f.ltr_adjustments) as ltr_adjustments
    ,sum(c.str_cancelled) as str_cancelled
    ,sum(c.ltr_cancelled) as ltr_cancelled
    ,sum(c.str_cancellation_voucher) as str_cancellation_voucher
    ,sum(c.ltr_cancellation_voucher) as ltr_cancellation_voucher
    ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date 
FROM {{ref('dim_unit_calendar_daily')}} uc
LEFT JOIN (SELECT id, corporate_sales_booking, updated_at FROM prod_repl.flatbook.units) u ON u.id = uc.unit_id
LEFT JOIN ue_financials f ON f.unit_id = uc.unit_id and to_date(f.date_stay) = to_date(uc.date)
LEFT JOIN ue_cancel_stay c on c.unit_id = uc.unit_id and to_date(c.date) = to_date(uc.date)
GROUP BY 1,2,3,4,5,6,7,8