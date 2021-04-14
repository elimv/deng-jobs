{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH fact_uet_buckets as
(
SELECT
  inquiry_id,
  unit_id,
  to_date(date_stay) as date_stay,
  tx_type,
  table_source,
  case when trim(lower(subcategory)) in ('other fee','other','corporate','corporate lease revenue','outstanding bill','oustanding bill','student lease revenue','rent','base fee','lease inquiry','refund - offsetting revenue - leasing','others','credit card - chargebacks','base_negative','base_adjustment','relocation','eci/lco fee','short term') then 'base'
       when trim(lower(subcategory)) ilike ('%cleaning%') then 'cleaning'
       when (trim(lower(subcategory)) in ('corporate housing - leasing - parking','corporate housing - leasing - pet fee','student leasing - partnership - incidental revenue','student leasing - leasing - pet fee','food and beverage','utilities','damage','parking','additional charge - damages - furniture & fixture','additional charge - shipping','additional charge - damages - unit','additional charge - damages - building','additional charge - lost keys','additional charge - towels/linens','corporate housing - partnership - parking revenue','student long term - leasing - incidental','corporate housing - leasing - incidental')
            or trim(lower(subcategory)) like ('%additional charge%') or trim(lower(subcategory)) like ('%incidental%')) then 'incidentals'
       when trim(lower(subcategory)) in ('channel commission','channel transaction fee (long term)', 'channel transaction fee', 'channel_commission_adjustment') then 'channel_commission'
       when trim(lower(subcategory)) in ('discount','member discount','price match','promotional discount','length of stay discount', 'discounts_adjustment') then 'discounts'
              when trim(lower(subcategory)) in ('hospitality discount', 'hospitality_discount_adjustment') then 'hospitality_discount'
       when trim(lower(subcategory)) in ('cancellation revenue') then 'cancelled'
       when trim(lower(subcategory)) in ('cancellation voucher') then 'cancellation_voucher' end uet_bucket,
  amount_usd,
  amount_local,
  payment_plan_present
FROM {{ref('fact_unit_economic_transactions')}}
),

fact_inquiry_payments as
(
SELECT
    inquiry_id,
    unit_id,
    date,
    currency,
    'payment_trx_sonder' as tx_type,
    table_source,
    'payment_trx_sonder' as uet_bucket,
    cash_payment_usd_by_los as cash_payment,
    credit_payment_usd_by_los as credit_payment,
    cash_payment_local_by_los as cash_payment_local,
    credit_payment_local_by_los as credit_payment_local
FROM {{ref('fact_inquiry_payment')}}
),

unit_payments as
(
SELECT
    p.unit_id,
    p.date,
    p.currency,
    sum(case when p.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and p.uet_bucket = 'payment_trx_sonder' and coalesce(i.payment_plan_present, FALSE) = FALSE then coalesce(p.cash_payment,0) end) as str_cash_payment,
    sum(case when p.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and p.uet_bucket = 'payment_trx_sonder' and coalesce(i.payment_plan_present, FALSE) = FALSE then coalesce(p.credit_payment,0) end) as str_credit_payment,
    sum(case when ((p.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and p.uet_bucket = 'payment_trx_sonder')) then coalesce(p.cash_payment,0) end) as ltr_cash_payment,
    sum(case when ((p.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and p.uet_bucket = 'payment_trx_sonder')) then coalesce(p.credit_payment,0) end) as ltr_credit_payment,

    sum(case when p.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and p.uet_bucket = 'payment_trx_sonder' and coalesce(i.payment_plan_present, FALSE) = FALSE then coalesce(p.cash_payment_local,0) end) as str_cash_payment_local,
    sum(case when p.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and p.uet_bucket = 'payment_trx_sonder' and coalesce(i.payment_plan_present, FALSE) = FALSE then coalesce(p.credit_payment_local,0) end) as str_credit_payment_local,
    sum(case when ((p.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and p.uet_bucket = 'payment_trx_sonder')) then coalesce(p.cash_payment_local,0) end) as ltr_cash_payment_local,
    sum(case when ((p.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and p.uet_bucket = 'payment_trx_sonder')
                      or (p.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and p.uet_bucket = 'payment_trx_sonder')) then coalesce(p.credit_payment_local,0) end) as ltr_credit_payment_local
FROM fact_inquiry_payments p
LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ref('dim_unit')}}) u ON u.id = p.unit_id
LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type, payment_plan_present FROM {{ref('fact_inquiry_stage')}}) i ON i.inquiry_id=p.inquiry_id and i.table_source=p.table_source
GROUP BY 1,2,3
),

ue_financials as
(
SELECT DISTINCT
    ue_trx.unit_id
    ,ue_trx.date_stay
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'base' then coalesce(ue_trx.amount_usd,0) end) as str_base
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'cleaning' then coalesce(ue_trx.amount_usd,0) end) as str_cleaning
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'incidentals' then coalesce(ue_trx.amount_usd,0) end) as str_incidentals
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'channel_commission' then coalesce(ue_trx.amount_usd,0) end) as str_channel_commission
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'discounts' and date_stay between '2020-02-01' and '2021-01-01' then coalesce(ue_trx.amount_usd,0)
              when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay >= '2021-01-01' then coalesce(ue_trx.amount_usd,0)
              when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay < '2020-02-01' then coalesce(ue_trx.amount_usd,0) end) as str_discounts
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'cancelled' then coalesce(ue_trx.amount_usd,0) end) as str_cancelled_stay
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'cancellation_voucher' then coalesce(ue_trx.amount_usd,0) end) as str_cancellation_voucher_stay
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'base')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'base')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'base')) then coalesce(ue_trx.amount_usd,0) end) as ltr_base
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cleaning')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cleaning')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'cleaning')) then coalesce(ue_trx.amount_usd,0) end) as ltr_cleaning
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'incidentals')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'incidentals')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'incidentals')) then coalesce(ue_trx.amount_usd,0) end) as ltr_incidentals
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'channel_commission')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'channel_commission')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'channel_commission')) then coalesce(ue_trx.amount_usd,0) end) as ltr_channel_commission
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay < '2020-02-01' )) then coalesce(ue_trx.amount_usd,0)
              when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay >= '2021-01-01' )) then coalesce(ue_trx.amount_usd,0)
              when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'discounts' and date_stay between '2020-02-01' and '2021-01-01' )) then coalesce(ue_trx.amount_usd,0) end) as ltr_discounts
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancelled')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancelled')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'cancelled')) then coalesce(ue_trx.amount_usd,0) end) as ltr_cancelled_stay
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'cancellation_voucher')) then coalesce(ue_trx.amount_usd,0) end) as ltr_cancellation_voucher_stay
    -- Local Currency
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'base' then coalesce(ue_trx.amount_local,0) end) as str_base_local
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'cleaning' then coalesce(ue_trx.amount_local,0) end) as str_cleaning_local
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'incidentals' then coalesce(ue_trx.amount_local,0) end) as str_incidentals_local
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'channel_commission' then coalesce(ue_trx.amount_local,0) end) as str_channel_commission_local
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'discounts' and date_stay between '2020-02-01' and '2021-01-01' then coalesce(ue_trx.amount_local,0)
              when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay >= '2021-01-01' then coalesce(ue_trx.amount_local,0)
              when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay < '2020-02-01' then coalesce(ue_trx.amount_local,0) end) as str_discounts_local
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'cancelled' then coalesce(ue_trx.amount_local,0) end) as str_cancelled_stay_local
    ,sum(case when ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and i.inquiry_type <> 'CorporateInquiry' and coalesce(i.payment_plan_present, FALSE) = FALSE and ue_trx.uet_bucket = 'cancellation_voucher' then coalesce(ue_trx.amount_local,0) end) as str_cancellation_voucher_stay_local
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'base')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'base')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'base')) then coalesce(ue_trx.amount_local,0) end) as ltr_base_local
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cleaning')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cleaning')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'cleaning')) then coalesce(ue_trx.amount_local,0) end) as ltr_cleaning_local
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'incidentals')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'incidentals')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'incidentals')) then coalesce(ue_trx.amount_local,0) end) as ltr_incidentals_local
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'channel_commission')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'channel_commission')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'channel_commission')) then coalesce(ue_trx.amount_local,0) end) as ltr_channel_commission_local
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay < '2020-02-01' )) then coalesce(ue_trx.amount_local,0)
              when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket in ('discounts', 'hospitality_discount') and date_stay >= '2021-01-01' )) then coalesce(ue_trx.amount_local,0)
              when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'discounts')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'discounts' and date_stay between '2020-02-01' and '2021-01-01' )) then coalesce(ue_trx.amount_local,0) end) as ltr_discounts_local
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancelled')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancelled')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'cancelled')) then coalesce(ue_trx.amount_local,0) end) as ltr_cancelled_stay_local
    ,sum(case when ((ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = FALSE and ue_trx.uet_bucket = 'cancellation_voucher')
                  or (ue_trx.table_source = 'inquiries' and (u.corporate_sales_booking = TRUE or i.inquiry_type = 'CorporateInquiry' or i.payment_plan_present = TRUE) and ue_trx.uet_bucket = 'cancellation_voucher')) then coalesce(ue_trx.amount_local,0) end) as ltr_cancellation_voucher_stay_local
FROM fact_uet_buckets ue_trx
LEFT JOIN (SELECT id, corporate_sales_booking FROM {{ref('dim_unit')}}) u ON u.id = ue_trx.unit_id
LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type, payment_plan_present FROM {{ref('fact_inquiry_stage')}}) i ON i.inquiry_id=ue_trx.inquiry_id and i.table_source=ue_trx.table_source
GROUP BY 1,2
),

ue_cancel_stay as
(SELECT
 ue_trx.unit_id
 ,to_date(ue_trx.date) as date
 ,sum(case when ue_trx.table_source = 'inquiries' and (corporate_sales_booking = FALSE or inquiry_type = 'CorporateInquiry') and trim(lower(subcategory)) = 'cancellation revenue' then coalesce(amount_usd,0) else 0 end) as str_cancelled
 ,sum(case when ue_trx.table_source = 'lease_inquiries' or corporate_sales_booking = TRUE and trim(lower(subcategory)) = 'cancellation revenue' then coalesce(amount_usd,0) else 0 end) as ltr_cancelled
 ,sum(case when ue_trx.table_source = 'inquiries' and (corporate_sales_booking = FALSE or inquiry_type = 'CorporateInquiry') and trim(lower(subcategory)) = 'cancellation voucher' then coalesce(amount_usd,0) else 0 end) as str_cancellation_voucher
 ,sum(case when ue_trx.table_source = 'lease_inquiries' or corporate_sales_booking = TRUE and trim(lower(subcategory)) = 'cancellation voucher' then coalesce(amount_usd,0) else 0 end) as ltr_cancellation_voucher
 --Local Currency
 ,sum(case when ue_trx.table_source = 'inquiries' and (corporate_sales_booking = FALSE or inquiry_type = 'CorporateInquiry') and trim(lower(subcategory)) = 'cancellation revenue' then coalesce(amount_local,0) else 0 end) as str_cancelled_local
 ,sum(case when ue_trx.table_source = 'lease_inquiries' or corporate_sales_booking = TRUE and trim(lower(subcategory)) = 'cancellation revenue' then coalesce(amount_local,0) else 0 end) as ltr_cancelled_local
 ,sum(case when ue_trx.table_source = 'inquiries' and (corporate_sales_booking = FALSE or inquiry_type = 'CorporateInquiry') and trim(lower(subcategory)) = 'cancellation voucher' then coalesce(amount_local,0) else 0 end) as str_cancellation_voucher_local
 ,sum(case when ue_trx.table_source = 'lease_inquiries' or corporate_sales_booking = TRUE and trim(lower(subcategory)) = 'cancellation voucher' then coalesce(amount_local,0) else 0 end) as ltr_cancellation_voucher_local
 FROM {{ref('fact_unit_economic_transactions')}} ue_trx
 LEFT JOIN (SELECT id, corporate_sales_booking FROM prod_repl.flatbook.units) u ON u.id = ue_trx.unit_id
 LEFT JOIN (SELECT inquiry_id, table_source, inquiry_type, payment_plan_present FROM {{ref('fact_inquiry_stage')}}) i on i.inquiry_id=ue_trx.inquiry_id and i.table_source=ue_trx.table_source
 WHERE ue_trx.subcategory in ('cancellation revenue', 'cancellation voucher')
GROUP BY 1,2
),

revenue_final as
(
SELECT DISTINCT
    concat(uc.unit_id, uc.date) as primary_key
    ,uc.unit_id
    ,uc.date
    ,uc.days_on_str
    ,uc.date_status
    ,uc.date_status_derived
    ,uc.table_source
    ,uc.date_status_id
    ,sum(nvl(f.str_base,0) + nvl(f.str_channel_commission,0) + nvl(f.str_discounts,0)) as str_base
    ,sum(nvl(f.str_cleaning,0)) as str_cleaning
    ,sum(nvl(f.str_incidentals,0)) as str_incidentals
    ,-1 * sum(nvl(f.str_channel_commission,0)) as str_channel_commission --discounts and channel commission are negative amounts
    ,-1 * sum(nvl(f.str_discounts,0)) as str_discounts
    ,sum(nvl(f.str_cancelled_stay,0)) as str_cancelled_stay
    ,-1 * sum(nvl(f.str_cancellation_voucher_stay,0)) as str_cancellation_voucher_stay
    ,sum(nvl(c.str_cancelled,0)) as str_cancelled
    ,-1 * sum(nvl(c.str_cancellation_voucher,0)) as str_cancellation_voucher
    ,sum(nvl(f.str_base,0) + nvl(f.str_discounts,0)) as str_net
    ,sum(nvl(f.str_base,0) + nvl(f.str_discounts,0) + nvl(f.str_cleaning,0)) as str_room
    ,sum(nvl(f.str_base,0) + nvl(f.str_cleaning,0) + nvl(f.str_incidentals,0)) as str_total
    ,sum(nvl(f.ltr_base,0) + nvl(f.ltr_channel_commission,0) + nvl(f.ltr_discounts,0)) as ltr_base
    ,sum(nvl(f.ltr_cleaning,0)) as ltr_cleaning
    ,sum(nvl(f.ltr_incidentals,0)) as ltr_incidentals
    ,-1 * sum(nvl(f.ltr_channel_commission,0)) as ltr_channel_commission
    ,-1 * sum(nvl(f.ltr_discounts,0)) as ltr_discounts
    ,sum(nvl(f.ltr_cancelled_stay,0)) as ltr_cancelled_stay
    ,-1 * sum(nvl(f.ltr_cancellation_voucher_stay,0)) as ltr_cancellation_voucher_stay
    ,sum(nvl(c.ltr_cancelled,0)) as ltr_cancelled
    ,-1 * sum(nvl(c.ltr_cancellation_voucher,0)) as ltr_cancellation_voucher
    ,sum(nvl(f.ltr_base,0) + nvl(f.ltr_discounts,0)) as ltr_net
    ,sum(nvl(f.ltr_base,0) + nvl(f.ltr_discounts,0) + nvl(f.ltr_cleaning,0)) as ltr_room
    ,sum(nvl(f.ltr_base,0) + nvl(f.ltr_cleaning,0) + nvl(f.ltr_incidentals,0)) as ltr_total
    --str + ltr USD revenue
    ,sum(nvl(f.str_base,0) + nvl(f.str_discounts,0) + nvl(f.ltr_base,0) + nvl(f.ltr_discounts,0)) as net_rev
    ,sum(nvl(f.str_base,0) + nvl(f.str_discounts,0) + nvl(f.str_cleaning,0) + nvl(f.ltr_base,0) + nvl(f.ltr_discounts,0) + nvl(f.ltr_cleaning,0)) as room_rev
    ,sum(nvl(f.str_base,0) + nvl(f.str_cleaning,0) + nvl(f.str_incidentals,0) + nvl(f.ltr_base,0) + nvl(f.ltr_cleaning,0) + nvl(f.ltr_incidentals,0)) as total_rev
    ,sum(nvl(f.str_base,0) + nvl(f.str_channel_commission,0) + nvl(f.str_discounts,0) + nvl(f.ltr_base,0) + nvl(f.ltr_channel_commission,0) + nvl(f.ltr_discounts,0)) as base_rev
    ,sum(nvl(f.str_cleaning,0) + nvl(f.ltr_cleaning,0)) as cleaning_rev
    ,sum(nvl(f.str_incidentals,0) + nvl(f.ltr_incidentals,0)) as incidentals_rev
    ,-1 * sum(nvl(f.str_channel_commission,0) + nvl(f.ltr_channel_commission,0)) as channel_commission_rev
    ,-1 * sum(nvl(f.str_discounts,0) + nvl(f.ltr_discounts,0)) as discounts_rev
    ,sum(nvl(f.str_cancelled_stay,0) + nvl(f.ltr_cancelled_stay,0)) as cancelled_stay_rev
    ,-1 * sum(nvl(f.str_cancellation_voucher_stay,0) + nvl(f.ltr_cancellation_voucher_stay,0)) as cancellation_voucher_stay_rev
    ,sum(nvl(c.str_cancelled,0) + nvl(c.ltr_cancelled,0)) as cancelled_rev
    ,-1 * sum(nvl(c.str_cancellation_voucher,0) + nvl(c.ltr_cancellation_voucher,0)) as cancellation_voucher_rev
    ,sum(nvl(p.str_cash_payment,0) + nvl(p.ltr_cash_payment,0)) as cash_payment
    ,-1 * sum(nvl(p.str_credit_payment,0) + nvl(p.ltr_credit_payment,0)) as credit_payment
    --Local Currency revenue amount
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_channel_commission_local,0) + nvl(f.str_discounts_local,0)) as str_base_local
    ,sum(nvl(f.str_cleaning_local,0)) as str_cleaning_local
    ,sum(nvl(f.str_incidentals_local,0)) as str_incidentals_local
    ,-1 * sum(nvl(f.str_channel_commission_local,0)) as str_channel_commission_local --discounts and channel commission are negative amounts
    ,-1 * sum(nvl(f.str_discounts_local,0)) as str_discounts_local
    ,sum(nvl(f.str_cancelled_stay_local,0)) as str_cancelled_stay_local
    ,-1 * sum(nvl(f.str_cancellation_voucher_stay_local,0)) as str_cancellation_voucher_stay_local
    ,sum(nvl(c.str_cancelled_local,0)) as str_cancelled_local
    ,-1 * sum(nvl(c.str_cancellation_voucher_local,0)) as str_cancellation_voucher_local
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_discounts_local,0)) as str_net_local
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_discounts_local,0) + nvl(f.str_cleaning_local,0)) as str_room_local
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_cleaning_local,0) + nvl(f.str_incidentals_local,0)) as str_total_local
    ,sum(nvl(f.ltr_base_local,0) + nvl(f.ltr_channel_commission_local,0) + nvl(f.ltr_discounts_local,0)) as ltr_base_local
    ,sum(nvl(f.ltr_cleaning_local,0)) as ltr_cleaning_local
    ,sum(nvl(f.ltr_incidentals_local,0)) as ltr_incidentals_local
    ,-1 * sum(nvl(f.ltr_channel_commission,0)) as ltr_channel_commission_local
    ,-1 * sum(nvl(f.ltr_discounts_local,0)) as ltr_discounts_local
    ,sum(nvl(f.ltr_cancelled_stay_local,0)) as ltr_cancelled_stay_local
    ,-1 * sum(nvl(f.ltr_cancellation_voucher_stay_local,0)) as ltr_cancellation_voucher_stay_local
    ,sum(nvl(c.ltr_cancelled_local,0)) as ltr_cancelled_local
    ,-1 * sum(nvl(c.ltr_cancellation_voucher_local,0)) as ltr_cancellation_voucher_local
    ,sum(nvl(f.ltr_base_local,0) + nvl(f.ltr_discounts_local,0)) as ltr_net_local
    ,sum(nvl(f.ltr_base_local,0) + nvl(f.ltr_discounts_local,0) + nvl(f.ltr_cleaning_local,0)) as ltr_room_local
    ,sum(nvl(f.ltr_base_local,0) + nvl(f.ltr_cleaning_local,0) + nvl(f.ltr_incidentals_local,0)) as ltr_total_local
    --str + ltr local currency revenue
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_discounts_local,0) + nvl(f.ltr_base_local,0) + nvl(f.ltr_discounts_local,0)) as net_rev_local
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_discounts_local,0) + nvl(f.str_cleaning_local,0) + nvl(f.ltr_base_local,0) + nvl(f.ltr_discounts_local,0) + nvl(f.ltr_cleaning_local,0)) as room_rev_local
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_cleaning_local,0) + nvl(f.str_incidentals_local,0) + nvl(f.ltr_base_local,0) + nvl(f.ltr_cleaning_local,0) + nvl(f.ltr_incidentals_local,0)) as total_rev_local
    ,sum(nvl(f.str_base_local,0) + nvl(f.str_channel_commission_local,0) + nvl(f.str_discounts_local,0) + nvl(f.ltr_base_local,0) + nvl(f.ltr_channel_commission_local,0) + nvl(f.ltr_discounts_local,0)) as base_rev_local
    ,sum(nvl(f.str_cleaning_local,0) + nvl(f.ltr_cleaning_local,0)) as cleaning_rev_local
    ,sum(nvl(f.str_incidentals_local,0) + nvl(f.ltr_incidentals_local,0)) as incidentals_rev_local
    ,-1 * sum(nvl(f.str_channel_commission_local,0) + nvl(f.ltr_channel_commission_local,0)) as channel_commission_rev_local
    ,-1 * sum(nvl(f.str_discounts_local,0) + nvl(f.ltr_discounts_local,0)) as discounts_rev_local
    ,sum(nvl(f.str_cancelled_stay_local,0) + nvl(f.ltr_cancelled_stay_local,0)) as cancelled_stay_rev_local
    ,-1 * sum(nvl(f.str_cancellation_voucher_stay_local,0) + nvl(f.ltr_cancellation_voucher_stay_local,0)) as cancellation_voucher_stay_rev_local
    ,sum(nvl(c.str_cancelled_local,0) + nvl(c.ltr_cancelled_local,0)) as cancelled_rev_local
    ,-1 * sum(nvl(c.str_cancellation_voucher_local,0) + nvl(c.ltr_cancellation_voucher_local,0)) as cancellation_voucher_rev_local
    ,sum(nvl(p.str_cash_payment_local,0) + nvl(p.ltr_cash_payment_local,0)) as cash_payment_local
    ,-1 * sum(nvl(p.str_credit_payment_local,0) + nvl(p.ltr_credit_payment_local,0)) as credit_payment_local

FROM {{ref('dim_unit_calendar_daily')}} uc
LEFT JOIN (SELECT id, corporate_sales_booking, updated_at FROM prod_repl.flatbook.units) u ON u.id = uc.unit_id
LEFT JOIN ue_financials f ON f.unit_id = uc.unit_id and to_date(f.date_stay) = to_date(uc.date)
LEFT JOIN ue_cancel_stay c ON c.unit_id = uc.unit_id and to_date(c.date) = to_date(uc.date)
LEFT JOIN unit_payments p ON p.unit_id = uc.unit_id and to_date(p.date) = to_date(uc.date)
GROUP BY 1,2,3,4,5,6,7,8
),

unit_currency as
(
SELECT DISTINCT u.id as unit_id
    ,dct.city_name as city_name
    ,dct.currency_code as currency
FROM {{ref('dim_unit')}} u
JOIN {{ref('dim_city')}} dct ON u.city_id = dct.id
)


SELECT DISTINCT
    rev.primary_key
    ,rev.unit_id
    ,rev.date
    ,rev.days_on_str
    ,rev.date_status
    ,rev.date_status_derived
    ,rev.table_source
    ,rev.date_status_id
    ,uc.currency --This is unit level currency not for the inquiry
    ,rev.str_base
    ,rev.str_cleaning
    ,rev.str_incidentals
    ,rev.str_channel_commission
    ,rev.str_discounts
    ,rev.str_cancelled_stay
    ,rev.str_cancellation_voucher_stay
    ,rev.str_cancelled
    ,rev.str_cancellation_voucher
    ,rev.str_net
    ,rev.str_room
    ,rev.str_total
    ,rev.ltr_base
    ,rev.ltr_cleaning
    ,rev.ltr_incidentals
    ,rev.ltr_channel_commission
    ,rev.ltr_discounts
    ,rev.ltr_cancelled_stay
    ,rev.ltr_cancellation_voucher_stay
    ,rev.ltr_cancelled
    ,rev.ltr_cancellation_voucher
    ,rev.ltr_net
    ,rev.ltr_room
    ,rev.ltr_total
    ,rev.net_rev
    ,rev.room_rev
    ,rev.total_rev
    ,rev.base_rev
    ,rev.cleaning_rev
    ,rev.incidentals_rev
    ,rev.channel_commission_rev
    ,rev.discounts_rev
    ,rev.cancelled_stay_rev
    ,rev.cancellation_voucher_stay_rev
    ,rev.cancelled_rev
    ,rev.cancellation_voucher_rev
    ,rev.cash_payment
    ,rev.credit_payment
    ,rev.str_base_local
    ,rev.str_cleaning_local
    ,rev.str_incidentals_local
    ,rev.str_channel_commission_local --discounts and channel commission are negative amounts
    ,rev.str_discounts_local
    ,rev.str_cancelled_stay_local
    ,rev.str_cancellation_voucher_stay_local
    ,rev.str_cancelled_local
    ,rev.str_cancellation_voucher_local
    ,rev.str_net_local
    ,rev.str_room_local
    ,rev.str_total_local
    ,rev.ltr_base_local
    ,rev.ltr_cleaning_local
    ,rev.ltr_incidentals_local
    ,rev.ltr_channel_commission_local
    ,rev.ltr_discounts_local
    ,rev.ltr_cancelled_stay_local
    ,rev.ltr_cancellation_voucher_stay_local
    ,rev.ltr_cancelled_local
    ,rev.ltr_cancellation_voucher_local
    ,rev.ltr_net_local
    ,rev.ltr_room_local
    ,rev.ltr_total_local
    ,rev.net_rev_local
    ,rev.room_rev_local
    ,rev.total_rev_local
    ,rev.base_rev_local
    ,rev.cleaning_rev_local
    ,rev.incidentals_rev_local
    ,rev.channel_commission_rev_local
    ,rev.discounts_rev_local
    ,rev.cancelled_stay_rev_local
    ,rev.cancellation_voucher_stay_rev_local
    ,rev.cancelled_rev_local
    ,rev.cancellation_voucher_rev_local
    ,rev.cash_payment_local
    ,rev.credit_payment_local
FROM revenue_final rev
LEFT JOIN unit_currency uc ON rev.unit_id = uc.unit_id 
