  {{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

WITH ue_financials AS (
		SELECT DISTINCT
			 unit_id
			, date
			, SUM(CASE WHEN tx_type = 'Revenue' THEN amount_usd END) as total_rev
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory in ('short term','Base Fee', 'Length of Stay Discount','Member Discount', 
                                'Hospitality Discount','Relocation','Other Fee','Promotional Discount',
                                'Damage','ECI/LCO Fee','Price Match','Voucher','Channel Commission','Other','Food And Beverage') AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_net
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cleaning revenue' AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_cleaning
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cancellation revenue' AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_cancelled
				, COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND category = 'guest lease' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'corporate' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory in ('short term','Base Fee', 'Length of Stay Discount','Member Discount', 
                                'Hospitality Discount','Relocation','Other Fee','Promotional Discount',
                                'Damage','ECI/LCO Fee','Price Match','Voucher','Channel Commission','Other','Food And Beverage') AND u.corporate_sales_booking = TRUE THEN amount_usd END),0) +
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
			, max(ue_trx.updated_at) as updated_at
		FROM {{ ref('unit_economic_transactions_v2') }} ue_trx
		LEFT JOIN (select id, corporate_sales_booking from {{ source('flatbook', 'units') }}) u on u.id = ue_trx.unit_id
		GROUP BY 1,2
	)

	SELECT DISTINCT
	concat(uc.unit_id, uc.date) as primary_key
	,uc.unit_id
	,uc.date
	,uc.status
	,uc.date_status_old
	,uc.days_on_str
    , case when u.corporate_sales_booking = FALSE and uc.status = 'available_days' then 'st_available'
        when u.corporate_sales_booking = TRUE and uc.status = 'available_days' then 'lt_available'
        else uc.date_status_old end as date_status_adj 
    ,max(uc.status_id) as date_status_id
        ,sum( total_rev) as 
        total_rev , sum( str_net) as 
        str_net , sum( str_cleaning) as 
        str_cleaning , sum( str_cancelled) as 
        str_cancelled , sum( ltr) as 
        ltr , sum( rent) as 
        rent , sum( total_direct_costs) as 
        total_direct_costs , sum( turnover) as 
        turnover , sum( channel_commission) as 
        channel_commission , sum( cc_fees) as 
        cc_fees , sum( customer_service) as 
        customer_service , sum( ha_costs) as 
        ha_costs , sum( utilities) as 
        utilities , sum( COALESCE(total_direct_costs,0)
		- COALESCE(turnover,0)
		- COALESCE(channel_commission,0)
		- COALESCE(cc_fees,0)
		- COALESCE(customer_service,0)
		- COALESCE(ha_costs,0)
		- COALESCE(utilities,0)) as other_direct_costs
	, sum(contribution) as contribution
	, coalesce(f.updated_at, u.updated_at, uc.date) as updated_at_not_null
	, f.updated_at
	FROM {{ ref('dim_unit_calendar') }} uc
        LEFT JOIN (select id, corporate_sales_booking, updated_at from {{ source('flatbook', 'units') }}) u on u.id = uc.unit_id
		LEFT JOIN ue_financials f on f.unit_id = uc.unit_id and f.date = uc.date

	{% if is_incremental() %}
  WHERE updated_at_not_null::timestamp_ntz > (select dateadd('day',-1,max(updated_at_not_null::timestamp_ntz)) from {{ this }} ) 
{% endif %}

GROUP BY 1,2,3,4,5,6,7, updated_at_not_null, f.updated_at
