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
		FROM {{source('anaplan', 'SONDER_FINANCE_UNIT_FORECASTING_1_1_SNOWFLAKE_EXPORT_COMBINED_VERSIONS_INFORMATION')}}
      WHERE "_FIVETRAN_DELETED" = FALSE
	)

SELECT
	 a.VERSIONS
    ,a.value AS "Created_Date"
    ,b.value AS "Type"
	,c.value AS "Notes"
FROM source_table A
LEFT JOIN source_table B ON a.VERSIONS = B.VERSIONS
LEFT JOIN source_table C ON a.VERSIONS = C.VERSIONS

WHERE
        A.ITEM = 'Created Date'
    AND B.ITEM = 'Type'
    AND C.ITEM = 'Notes';