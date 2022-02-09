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
      WHERE "_FIVETRAN_DELETED" = FALSE
	)

SELECT
	 A.VERSIONS
	,TO_DATE(A.VALUE, 'MON YY') AS "START_PERIOD"
	,TO_DATE(B.VALUE, 'MON YY') AS "END_PERIOD"
	,C.VALUE AS "UNIT_FORECASTING_KEY"
	,D.VALUE AS "TYPE"
	,E.VALUE AS "CREATED_DATE"
	,F.VALUE AS "NOTES"
FROM source_table A
LEFT JOIN source_table B ON a.VERSIONS = B.VERSIONS
LEFT JOIN source_table C ON a.VERSIONS = C.VERSIONS
LEFT JOIN source_table D ON a.VERSIONS = D.VERSIONS
LEFT JOIN source_table E ON a.VERSIONS = E.VERSIONS
LEFT JOIN source_table F ON a.VERSIONS = F.VERSIONS
WHERE
        A.ITEM = 'Start Period'
    AND B.ITEM = 'End Period_Reporting'
    AND C.ITEM = 'Unit Forecasting Key'
    AND D.ITEM = 'Type'
    AND E.ITEM = 'Created Date'
    AND F.ITEM = 'Notes'