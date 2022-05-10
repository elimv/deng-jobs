{{
    config(
        materialized="table"
    )
}}



with source_table as (
SELECT
	 line_item as group_level
	,l_4_cost_center as cc
	,VALUE level_value
FROM {{source('anaplan', 'SONDER_DATA_HUB_INCOME_STATEMENT_SNOWFLAKE_EXPORT_COST_CENTER_HIERARCHY')}}
WHERE "_FIVETRAN_DELETED" = FALSE 
AND line_item IN ('L1','L2','L3','L4'))

, pivot_data as (
	SELECT *
	FROM source_table
		pivot
			( MAX(level_value)
		FOR group_level IN ('L1','L2','L3','L4'))
		AS pvt
			(CC, Organization, Department, Team, Cost_Center)
)

SELECT
	 cc
	,organization
	,department
	,team
	,cost_center
from pivot_data
order by organization, department, team, cost_center