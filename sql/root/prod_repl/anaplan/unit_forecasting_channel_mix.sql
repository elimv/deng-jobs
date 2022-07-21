{{
    config(
        materialized="table"
    )
}}

SELECT 
	  LIVE_VERSION as Version
	, CITY
	, CHANNEL
	, to_date(PERIOD, 'YYYY-MM') AS month 
	, VALUE::decimal(7,4) AS channel_mix 
FROM PROD_REPL.ANAPLAN.SONDER_PROD_1_UNIT_FORECASTING_1_1_SNOWFLAKE_CHANNEL_MIX
WHERE LINE_ITEM = 'Channel Mix'
AND {{ remove_fivetran_deleted_rows() }}