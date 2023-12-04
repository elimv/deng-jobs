{{
config(
materialized='incremental'
)
}}

WITH ue_financials AS (
		SELECT
			unit_id
			, date
			, SUM(CASE WHEN tx_type = 'Revenue' THEN amount_usd END) as total_rev
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'short term' AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_net
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cleaning revenue' AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_cleaning
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cancellation revenue' AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_cancelled
				, COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND category = 'guest lease' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'corporate' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'short term' AND u.corporate_sales_booking = TRUE THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cleaning revenue' AND u.corporate_sales_booking = TRUE THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cancellation revenue' AND u.corporate_sales_booking = TRUE THEN amount_usd END),0) ltr
			, SUM(CASE WHEN tx_type in ('Expense','COGS') and category in ('cost of sales') THEN amount_usd END) as rent
			, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND category not in ('cost of sales') THEN amount_usd END) as total_direct_costs
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND category = 'turnover' THEN amount_usd END) as turnover
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'channel commission' THEN amount_usd END) as channel_commission
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'credit card fees' THEN amount_usd END) as cc_fees
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'customer service' THEN amount_usd END) as customer_service
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'ha direct' THEN amount_usd END) as ha_costs
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory in ('electricity', 'gas', 'water', 'internet') THEN amount_usd END) as utilities
			, SUM(CASE WHEN is_lac = false THEN amount_usd END) as contribution
		FROM {{ source('dashboards', 'unit_economic_transactions') }} ue_trx
		LEFT JOIN (select id, corporate_sales_booking from {{ source('flatbook', 'units') }} ) u on u.id = ue_trx.unit_id
		GROUP BY unit_id, date
	)

	SELECT
	uc.date
	, uc.unit_id
	, uc.date_status
	, uc.date_status_id
	, uc.days_on_str
	, total_rev
	, str_net
	, str_cleaning
	, str_cancelled
	, ltr
	, rent
	, total_direct_costs
	, turnover
	, channel_commission
	, cc_fees
	, customer_service
	, ha_costs
	, utilities
	, COALESCE(total_direct_costs,0)
		- COALESCE(turnover,0)
		- COALESCE(channel_commission,0)
		- COALESCE(cc_fees,0)
		- COALESCE(customer_service,0)
		- COALESCE(ha_costs,0)
		- COALESCE(utilities,0) as other_direct_costs
	, contribution
  , to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date
	, case when u.corporate_sales_booking = FALSE and uc.date_status = 'available_days' then 'st_available'
			when u.corporate_sales_booking = TRUE and uc.date_status = 'available_days' then 'lt_available'
			else uc.date_status end as date_status_adj
	, uc.date_status_old
	FROM {{ source('dashboards', 'unit_calendars') }} uc
        LEFT JOIN (select id, corporate_sales_booking from {{ source('flatbook', 'units') }} ) u on u.id = uc.unit_id
		LEFT JOIN ue_financials f on f.unit_id = uc.unit_id and f.date = uc.date
	WHERE ((contribution is not null) OR (date_status is not null))
	ORDER BY 2,1
