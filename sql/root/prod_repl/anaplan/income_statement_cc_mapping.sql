{{
    config(
        materialized="table"
    )
}}



with source_table as (
SELECT
	 upper(line_item) as group_level
	,l_4_cost_center as cost_center
	,value as level_value
FROM {{source('anaplan', 'sonder_prod_2_income_statement_snowflake_export_cost_center_hierarchy')}}
WHERE COALESCE(_fivetran_deleted, FALSE) = FALSE
AND upper(line_item) IN ('L1','L2','L3'))

, pivot_data as (
	SELECT *
	FROM source_table
		pivot
			( MAX(level_value)
		FOR group_level IN ('L1','L2','L3'))
		AS pvt
			(Cost_Center, Organization, Department, Team)
)

SELECT
	 organization
	,department
	,team
	,cost_center
from pivot_data
order by organization, department, team, cost_center