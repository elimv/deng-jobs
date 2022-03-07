{{
    config(
        materialized="table"
    )
}}

WITH source_table AS
	(
		SELECT
			 LINE_ITEM AS ITEM
			,COMBINED_VERSIONS AS VERSIONS
			,VALUE
		FROM {{source('anaplan', 'sonder_finance_unit_forecasting_1_1_snowflake_export_combined_versions_information')}}
      WHERE _FIVETRAN_DELETED = FALSE
	)


SELECT * 
FROM source_table
    pivot(max(value) for ITEM in ('Created Date','Type','Notes'))
      AS pvt (versions, created_date, type, notes)