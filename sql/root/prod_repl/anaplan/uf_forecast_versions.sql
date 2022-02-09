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
      WHERE "_FIVETRAN_DELETED" = FALSE
	)

SELECT
	 a.VERSIONS
    ,A.VALUE AS "CREATED_DATE"
    ,B.VALUE AS "TYPE"
	,C.VALUE AS "NOTES"
FROM source_table A
LEFT JOIN source_table B ON a.VERSIONS = B.VERSIONS
LEFT JOIN source_table C ON a.VERSIONS = C.VERSIONS

WHERE
        A.ITEM = 'Created Date'
    AND B.ITEM = 'Type'
    AND C.ITEM = 'Notes'