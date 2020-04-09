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
			,table_source
			, SUM(CASE WHEN tx_type = 'Revenue' THEN amount_usd END) as total_rev
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory in ('short term','Base Fee', 'Length of Stay Discount','Member Discount', 
                                'Hospitality Discount','Relocation','Other Fee','Promotional Discount',
                                'Damage','ECI/LCO Fee','Price Match','Voucher','Other','Food And Beverage') AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_net
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cleaning revenue' AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_cleaning
				, SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cancellation revenue' AND u.corporate_sales_booking = FALSE THEN amount_usd END) as str_cancelled
				, COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND category = 'guest lease' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'corporate' THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory in ('short term','Base Fee', 'Length of Stay Discount','Member Discount', 
                                'Hospitality Discount','Relocation','Other Fee','Promotional Discount',
                                'Damage','ECI/LCO Fee','Price Match','Voucher','Other','Food And Beverage') AND u.corporate_sales_booking = TRUE THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cleaning revenue' AND u.corporate_sales_booking = TRUE THEN amount_usd END),0) +
				  COALESCE(SUM(CASE WHEN tx_type = 'Revenue' AND subcategory = 'cancellation revenue' AND u.corporate_sales_booking = TRUE THEN amount_usd END),0) ltr
				, SUM(CASE WHEN tx_type = 'Revenue' and is_lac = false AND subcategory = 'Channel Commission' THEN amount_usd END) as channel_commission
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
        ,sum( total_rev) as total_rev 
        , sum( str_net) as str_net 
        , sum( str_cleaning) as str_cleaning 
        , sum( str_cancelled) as str_cancelled 
        , sum( ltr) as ltr 
        , sum( channel_commission) as channel_commission 
	, coalesce(f.updated_at, u.updated_at, uc.date) as updated_at_not_null
	, f.updated_at
	FROM {{ ref('dim_unit_calendar_daily') }} uc
        LEFT JOIN (select id, corporate_sales_booking, updated_at from {{ source('flatbook', 'units') }}) u on u.id = uc.unit_id
		LEFT JOIN ue_financials f on f.unit_id = uc.unit_id and to_date(f.date) = to_date(uc.date) and uc.table_source=f.table_source

	{% if is_incremental() %}
  WHERE updated_at_not_null::timestamp_ntz > (select dateadd('day',-1,max(updated_at_not_null::timestamp_ntz)) from {{ this }} ) 
{% endif %}

GROUP BY 1,2,3,4,5,6,7,8, updated_at_not_null, f.updated_at
