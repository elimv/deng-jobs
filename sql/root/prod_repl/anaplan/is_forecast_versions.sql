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
		FROM {{source('anaplan', 'sonder_data_hub_income_statement_snowflake_export_combined_versions_information')}}
      WHERE _FIVETRAN_DELETED = FALSE
	)

SELECT
	X.Versions
	,TO_DATE(A.VALUE, 'MON YY') AS START_PERIOD
	,TO_DATE(B.VALUE, 'MON YY') AS END_PERIOD
	,C.VALUE AS UNIT_FORECASTING_KEY
	,D.VALUE AS TYPE
	,E.VALUE AS CREATED_DATE
	,F.VALUE AS NOTES
FROM (select distinct versions from source_table) x
LEFT JOIN source_table A ON x.VERSIONS = A.VERSIONS AND A.ITEM = 'Start Period'
LEFT JOIN source_table B ON x.VERSIONS = B.VERSIONS AND B.ITEM = 'End Period_Reporting'
LEFT JOIN source_table C ON x.VERSIONS = C.VERSIONS AND C.ITEM = 'Unit Forecasting Key'
LEFT JOIN source_table D ON x.VERSIONS = D.VERSIONS AND D.ITEM = 'Type'
LEFT JOIN source_table E ON x.VERSIONS = E.VERSIONS AND E.ITEM = 'Created Date'
LEFT JOIN source_table F ON x.VERSIONS = F.VERSIONS AND F.ITEM = 'Notes'