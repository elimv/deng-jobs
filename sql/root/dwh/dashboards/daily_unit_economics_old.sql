WITH ue_financials AS (
		SELECT
			unit_id
			, date
			, SUM(CASE WHEN tx_type = 'Revenue' THEN amount_usd END) as total_rev
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'short term' THEN amount_usd END) as str_net
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cleaning revenue' THEN amount_usd END) as str_cleaning
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cancellation revenue' THEN amount_usd END) as str_cancelled
				, COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND category = 'guest lease' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'corporate' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'short term' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cleaning revenue' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cancellation revenue' THEN amount_usd END),0) ltr
			, SUM(CASE WHEN tx_type in ('Expense','COGS') and category in ('cost of sales') THEN amount_usd END) as rent
			, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND category not in ('cost of sales') THEN amount_usd END) as total_direct_costs
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND category = 'turnover' THEN amount_usd END) as turnover
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'channel commission' THEN amount_usd END) as channel_commission
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'credit card fees' THEN amount_usd END) as cc_fees
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'customer service' THEN amount_usd END) as customer_service
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory = 'ha direct' THEN amount_usd END) as ha_costs
				, SUM(CASE WHEN tx_type = 'Expense' and is_lac = false AND subcategory in ('electricity', 'gas', 'water', 'internet') THEN amount_usd END) as utilities
			, SUM(CASE WHEN is_lac = false THEN amount_usd END) as contribution
		FROM {{ ref('unit_economic_transactions') }} ue_trx
		GROUP BY 1,2
	)

	SELECT
	uc.*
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
	FROM {{ ref('unit_calendars_old') }} uc
		LEFT JOIN ue_financials f on f.unit_id = uc.unit_id and f.date = uc.date
	WHERE ((contribution is not null) OR (date_status is not null))
	ORDER BY 2,1
