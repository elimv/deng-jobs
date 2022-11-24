{{
    config(
        materialized="table"
    )
}}

SELECT 
	  SNAPSHOT_VERSION as version
	, city
	, channel
	, to_date(PERIOD, 'YYYY-MM') AS month 
	, value::decimal(7,4) AS channel_mix 
FROM 
	{{ source('anaplan', 'sonder_prod_1_unit_forecasting_1_1_snowflake_export_map_channel_mix_snapshots') }}
WHERE line_item = 'Channel Mix'
AND {{ remove_fivetran_deleted_rows() }}