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


, pivot_data as(
				select * 
				from source_table
					pivot(max(value) for ITEM in
									('Start Period'
									 ,'End Period_Reporting'
									 ,'Unit Forecasting Key'
									 ,'Type'
									 ,'Created Date'
									 ,'Notes'))
					as pvt
							(versions
							,start_period
							,end_period_reporting
							,unit_forecasting_key
							,type
							,created_date
							,notes)
					)


SELECT 
     versions
    ,TO_DATE(start_period, 'MON YY') as start_period
    ,TO_DATE(end_period_reporting, 'MON YY') as end_period_reporting
    ,unit_forecasting_key
    ,type
    ,created_date
    ,notes
FROM pivot_data