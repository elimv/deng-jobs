{{
    config(
        materialized="table"
    )
}}

WITH source_table AS
	(
		SELECT
			 LINE_ITEM AS ITEM
			,COMBINED_VERSION AS VERSIONS
			,VALUE
		FROM {{ ref ( 'sonder_finance_unit_forecasting_1_1_snowflake_export_combined_versions_information')}}
	)


SELECT * 
FROM source_table
    pivot(max(value) for ITEM in ('Created Date','Type','Notes'))
      AS pvt (versions, created_date, type, notes)