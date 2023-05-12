{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
	SELECT
		 line_item
		,expense_subtype
		,value 
	FROM {{source('anaplan-airflow', 'sonder_prod_2_income_statement_snowflake_export_expense_subtype')}}
	WHERE upper(line_item) IN ('L1','L2','L3')
	)

, pivot_data AS (
	SELECT *
	FROM source_table
		pivot
			( max(value) FOR line_item IN ('L1','L2','L3') )
		AS pvt
			(account, expense_group, expense_type,expense_subtype )
	)
	
SELECT
	 expense_group
	,expense_type
	,expense_subtype
FROM pivot_data
ORDER BY expense_group, expense_type, expense_subtype