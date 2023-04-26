{{
    config(
        materialized="table"
    )
}}

WITH source_table AS (
		SELECT
			src.line_item,
			src.city,
			src.value
		FROM {{ source('anaplan-airflow', 'sonder_prod_1_unit_forecasting_1_1_snowflake_export_sys_city') }} as src
		)

, city_mapping AS (
	SELECT *
	  FROM source_table AS src
	  PIVOT
	  (
	    MAX(src.value)
	    FOR src.line_item IN (
	        'Geo'
	      , 'Region'
	      , 'Code'
	    )
	  ) AS pvt (
	      City
	    , Geo
	    , Region
	    , Code
	  ) )

SELECT
	  geo
	, region
	, code
	, city
FROM city_mapping
ORDER BY geo, region, code