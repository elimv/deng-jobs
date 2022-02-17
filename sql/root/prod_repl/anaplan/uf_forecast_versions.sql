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

SELECT
	 X.VERSIONS
    ,A.VALUE AS CREATED_DATE
    ,B.VALUE AS TYPE
	,C.VALUE AS NOTES
FROM (select distinct versions from source_table) x
LEFT JOIN source_table A ON X.VERSIONS = A.VERSIONS and A.ITEM = 'Created Date'
LEFT JOIN source_table B ON X.VERSIONS = B.VERSIONS and B.ITEM = 'Type'
LEFT JOIN source_table C ON X.VERSIONS = C.VERSIONS and C.ITEM = 'Notes'