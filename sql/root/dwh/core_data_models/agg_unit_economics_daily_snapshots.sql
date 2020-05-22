{{config(materialized='incremental')}}

WITH fact_uet_buckets as
(
SELECT
  unit_id,
  date,
  tx_type,
  table_source,
  case when lower(tx_type) = 'revenue' and trim(lower(subcategory)) in ('promotional discount','base fee','price match','short term','length of stay discount','relocation','lease inquiry','oustanding bill','corporate lease revenue','student lease revenue','additional charge - other - leasing','base fee','discount','corporate housing - leasing - incidental','refund - offsetting revenue - leasing','student leasing - partnership - incidental revenue','student long term - leasing - incidental','corporate','voucher','rent') then 'net_rev'
       when lower(tx_type) = 'revenue' and trim(lower(subcategory)) ilike ('%cleaning%') then 'cleaning_rev'
       when lower(tx_type) = 'revenue' and trim(lower(subcategory)) in ('cancellation revenue') then 'cancel_rev'
       when lower(tx_type) = 'expense' and trim(lower(subcategory)) in ('channel commission','channel transaction fee (long term)', 'channel transaction fee') then 'commission_rev'
       when lower(tx_type) = 'revenue' and trim(lower(subcategory)) in ('other fee','eci/lco fee','food and beverage','other','damage','additional charge - towels/linens','corporate housing - leasing - pet fee','corporate housing - partnership - parking revenue','additional charge - damages - unit','additional charge - damages - building','additional charge - lost keys','corporate housing - leasing - parking','credit card - chargebacks','student leasing - leasing - pet fee','additional charge - damages - furniture & fixture','additional charge - shipping','others','parking','utilities') then 'incidental_rev'
       when lower(tx_type) = 'revenue' and (trim(lower(subcategory)) like ('%corporate%') or trim(lower(subcategory)) like ('%leasing%') or trim(lower(subcategory)) like ('%lease%')) and trim(subcategory) not ilike '%cleaning%' then 'net_rev'
       when lower(tx_type) = 'revenue' and (trim(lower(subcategory)) like ('%additional charge%')) then 'incidental_rev' 
       when lower(tx_type) = 'revenue' and (trim(lower(subcategory)) = ('cancellation voucher')) then 'cancellation_voucher'
       when lower(tx_type) = 'expense' and (trim(lower(subcategory)) in ('member discount','hospitality discount')) then 'discounts' 
       when lower(tx_type) = 'revenue' and (trim(lower(subcategory)) in ('adjustment','negative revenue')) then 'adjustments_rev'
       when lower(tx_type) = 'expense' and (trim(lower(subcategory)) in ('adjustment','negative revenue')) then 'adjustments_expense' end uet_bucket,
  amount_usd
FROM {{ ref('fact_unit_economic_transactions') }}
),

ue_financials as
(
SELECT DISTINCT
      ue_trx.unit_id
    , ue_trx.date
    , sum(case when lower(ue_trx.tx_type) = 'revenue' then ue_trx.amount_usd end) as total_rev

    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'net_rev' then ue_trx.amount_usd end) as str_net
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cleaning_rev' then ue_trx.amount_usd end) as str_cleaning
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancel_rev' then ue_trx.amount_usd end) as str_cancelled
    , sum(case when lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'commission_rev' then ue_trx.amount_usd end) as str_channel_commission
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'incidental_rev'  then ue_trx.amount_usd end) as str_incidentals
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancellation_voucher'  then ue_trx.amount_usd end) as str_cancellation_voucher
    , sum(case when lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts'  then ue_trx.amount_usd end) as str_discounts
    , sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'adjustments_rev'  then ue_trx.amount_usd end) as str_adjustments_revenue
    , sum(case when lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'adjustments_expense'  then ue_trx.amount_usd end) as str_adjustments_expense
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'net_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'net_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'net_rev')) then ue_trx.amount_usd end) as ltr_net
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cleaning_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cleaning_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cleaning_rev')) then ue_trx.amount_usd end) as ltr_cleaning
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancel_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancel_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancel_rev')) then ue_trx.amount_usd end) as ltr_cancelled
    , sum(case when ((lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'commission_rev')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'commission_rev')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'commission_rev')) then ue_trx.amount_usd end) as ltr_channel_commission
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'incidental_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'incidental_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'incidental_rev')) then ue_trx.amount_usd end) as ltr_incidentals
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancellation_voucher')) then ue_trx.amount_usd end) as ltr_cancellation_voucher
    , sum(case when ((lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')) then ue_trx.amount_usd end) as ltr_discounts
    , sum(case when ((lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'adjustments_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'adjustments_rev')
                  or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'adjustments_rev')) then ue_trx.amount_usd end) as ltr_adjustments_revenue
    , sum(case when ((lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'adjustments_expense')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'adjustments_expense')
                  or (lower(ue_trx.tx_type) = 'expense' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'adjustments_expense')) then ue_trx.amount_usd end) as ltr_adjustments_expense
FROM fact_uet_buckets ue_trx
LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ source('flatbook', 'units') }}) u ON u.id = ue_trx.unit_id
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
    ,sum(f.total_rev) as total_rev
    ,sum(f.str_net) as str_net
    ,sum(f.str_cleaning) as str_cleaning
    ,sum(f.str_cancelled) as str_cancelled
    ,sum(f.str_channel_commission) as str_channel_commission
    ,sum(f.str_incidentals) as str_incidentals
    ,sum(f.str_cancellation_voucher) as str_cancellation_voucher
    ,sum(f.str_discounts) as str_discounts
    ,sum(f.str_adjustments_revenue) as str_adjustments_revenue
    ,sum(f.str_adjustments_expense) as str_adjustments_expense
    ,sum(f.ltr_net) as ltr_net
    ,sum(f.ltr_cleaning) as ltr_cleaning
    ,sum(f.ltr_cancelled) as ltr_cancelled
    ,sum(f.ltr_channel_commission) as ltr_channel_commission
    ,sum(f.ltr_incidentals) as ltr_incidentals
    ,sum(f.ltr_cancellation_voucher) as ltr_cancellation_voucher
    ,sum(f.ltr_discounts) as ltr_discounts
    ,sum(f.ltr_adjustments_revenue) as ltr_adjustments_revenue
    ,sum(f.ltr_adjustments_expense) as ltr_adjustments_expense
    ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date     
FROM {{ ref('dim_unit_calendar_daily') }} uc
LEFT JOIN (SELECT id, corporate_sales_booking, updated_at FROM {{ source('flatbook', 'units') }}) u ON u.id = uc.unit_id
LEFT JOIN ue_financials f ON f.unit_id = uc.unit_id and to_date(f.date) = to_date(uc.date)
GROUP BY 1,2,3,4,5,6,7,8