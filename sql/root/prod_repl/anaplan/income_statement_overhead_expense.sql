{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
		SELECT 
			  src.LINE_ITEM
			, src.COMBINED_VERSIONS
			, src.L4_COST_CENTER
			, src.L3_EXPENSE_SUBTYPE
			, src.FUNCTIONAL_AREA
			, src.PERIOD
			, src.value
		FROM {{ref('incr_income_statement_overhead_expense')}} AS src
		WHERE
		src.line_item IN 
		(
			'Bottoms Up Amount'
		  , 'HC Hedges'
		  , 'Plugs'
		  , 'Amount USD'
		)
		AND PERIOD NOT ILIKE '%all'
		AND PERIOD NOT ILIKE '%fy%'
		)

, pivot_metrics AS (
	SELECT *
	  FROM source_table AS src
	  PIVOT
	  (
	    MAX(src.value)
	    FOR src.line_item IN (
			'Bottoms Up Amount'
		  , 'HC Hedges'
		  , 'Plugs'
		  , 'Amount USD'
	    )
	  ) AS pvt (
	      forecast_version
	    , cost_center
	    , expense_subtype
	    , functional_area
	    , period
	    , bottoms_up
	    , hc_hedges
	    , plugs
	    , amount_usd
	  ) )

SELECT 
	  a.forecast_version
    , a.cost_center
    , a.expense_subtype
    , a.functional_area
    , TO_DATE(a.period, 'YYYY-MM') AS month
    , a.bottoms_up::float AS bottoms_up
    , a.hc_hedges::float AS hc_hedges
    , a.plugs::float AS plugs
    , a.amount_usd::float AS amount_usd
FROM pivot_metrics a
ORDER BY a.forecast_version, a.cost_center, a.expense_subtype, a.period