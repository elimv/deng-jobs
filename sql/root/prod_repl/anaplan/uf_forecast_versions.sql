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
		FROM {{ ref ( 'incr_uf_forecast_versions')}}
	)


SELECT * 
FROM source_table
    pivot(max(value) for ITEM in ('Created Date','Type','Notes'))
      AS pvt (versions, created_date, type, notes)