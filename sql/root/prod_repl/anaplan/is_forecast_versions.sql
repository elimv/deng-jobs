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
		FROM {{source('anaplan', 'SONDER_DATA_HUB_INCOME_STATEMENT_SNOWFLAKE_EXPORT_COMBINED_VERSIONS_INFORMATION')}}
      WHERE "_FIVETRAN_DELETED" = FALSE
	)

SELECT
	 a.VERSIONS
	,TO_DATE(a.value, 'MON YY') AS "Start_Period"
	,TO_DATE(b.value, 'MON YY') AS "End_Period"
	,c.value AS "Unit_Forecasting_Key"
	,d.value AS "Type"
	,e.value AS "Created_Date"
	,f.value AS "Notes"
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
    AND F.ITEM = 'Notes';