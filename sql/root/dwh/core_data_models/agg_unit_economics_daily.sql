{{config(materialized='table')}}

WITH ue_financials AS (
		SELECT DISTINCT
			 ue_trx.unit_id
			, ue_trx.date
			, sum(case when lower(ue_trx.tx_type) = 'revenue' then ue_trx.amount_usd end) as total_rev

			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and trim(lower(ue_trx.subcategory)) in ('promotional discount','base fee','member discount','price match','hospitality discount','negative revenue','short term','length of stay discount','relocation','adjustment')  then ue_trx.amount_usd end) as str_net
			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and trim(lower(ue_trx.subcategory)) = 'cleaning revenue' then ue_trx.amount_usd end) as str_cleaning
			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and trim(lower(ue_trx.subcategory)) = 'cancellation revenue' then ue_trx.amount_usd end) as str_cancelled
			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and trim(lower(ue_trx.subcategory)) = 'channel commission' then ue_trx.amount_usd end) as str_channel_commission
			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = FALSE and trim(lower(ue_trx.subcategory)) in ('other fee','eci/lco fee','food and beverage','other','damage') then ue_trx.amount_usd end) as str_incidentals

			, sum(case when (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and trim(lower(ue_trx.subcategory)) in ('lease inquiry','oustanding bill','corporate lease revenue','student lease revenue','additional charge - other - leasing','base fee','discount','corporate housing - leasing - incidental','refund - offsetting revenue - leasing','student leasing - partnership - incidental revenue','student long term - leasing - incidental'))
			             or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'inquiries' and u.corporate_sales_booking = TRUE and trim(lower(ue_trx.subcategory)) in ('corporate'))
			             or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and (trim(lower(ue_trx.subcategory)) like ('%corporate%') or trim(lower(ue_trx.subcategory)) like ('%leasing%') or trim(lower(ue_trx.subcategory)) like ('%lease%'))) then ue_trx.amount_usd end) as ltr_net
			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and trim(lower(ue_trx.subcategory)) = 'cleaning revenue' then ue_trx.amount_usd end) as ltr_cleaning
			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and trim(lower(ue_trx.subcategory)) = 'cancellation revenue' then ue_trx.amount_usd end) as ltr_cancelled
			, sum(case when lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and trim(lower(ue_trx.subcategory)) = 'channel transaction fee (long term)' then ue_trx.amount_usd end) as ltr_channel_commission
			, sum(case when (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and trim(lower(ue_trx.subcategory)) in ('additional charge - towels/linens','corporate housing - leasing - pet fee','corporate housing - partnership - parking revenue','additional charge - damages - unit','additional charge - damages - building','additional charge - lost keys','corporate housing - leasing - parking','credit card - chargebacks','student leasing - leasing - pet fee','additional charge - damages - furniture & fixture','additional charge - shipping'))
			             or (lower(ue_trx.tx_type) = 'revenue' and ue_trx.table_source = 'lease_inquiries' and u.corporate_sales_booking = TRUE and trim(lower(ue_trx.subcategory)) like ('%additional charge%')) then ue_trx.amount_usd end) as ltr_incidentals

			, max(ue_trx.updated_at) as updated_at
		FROM {{ ref('fact_unit_economic_transactions') }} ue_trx
		LEFT JOIN (select id, corporate_sales_booking from {{ source('flatbook', 'units') }}) u on u.id = ue_trx.unit_id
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
    ,sum(f.ltr_net) as ltr_net
    ,sum(f.ltr_cleaning) as ltr_cleaning
    ,sum(f.ltr_cancelled) as ltr_cancelled
    ,sum(f.ltr_channel_commission) as ltr_channel_commission
    ,sum(f.ltr_incidentals) as ltr_incidentals
FROM {{ ref('dim_unit_calendar_daily') }} uc
LEFT JOIN (select id, corporate_sales_booking, updated_at from {{ source('flatbook', 'units') }}) u ON u.id = uc.unit_id
LEFT JOIN ue_financials f ON f.unit_id = uc.unit_id and to_date(f.date) = to_date(uc.date)
GROUP BY 1,2,3,4,5,6,7,8