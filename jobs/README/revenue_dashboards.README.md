# revenue_dashboards

## Description
WPR & GCM dashboards owned by Revenue - Performance presents consolidated view of internal & external data
   * WPR `Weekly Performance Report`

## Source
1. Snowflake: Hotel data [ from Smith Travel Research (STR) ] `DWH.SMITH_TRAVEL_RESEARCH.HOTEL_MARKET_DAILY`
2. Snowflake: AirBnB data [ from AirDNA ] `DWH.AIRDNA.<tables>`
3. Snowflake: Flatbook internal data `PROD_REPL.FLATBOOK.<tables>`
4. Snowflake: CDM & Snapshots `PROD_REPL.CORE_DATA_MODELS.<tables>` `PROD_REPL.CDM_SNAPSHOTS.<tables>`

## Target
1. STR dataset 
    * `PROD_REPL.DASHBOARDS.WPR_STR_DATA`
2. Airbnb dataset 
    * `PROD_REPL.DASHBOARDS.WPR_AIRBNB_DATA`
3. Flatbook dataset 
    * `PROD_REPL.DASHBOARDS.WPR_EXPECTED_METRICS_BUILDING`
4. Flatbook dataset 
    * `PROD_REPL.DASHBOARDS.GCM_RAMP_SONDER_DATA`   
5. Snapshots for each of WPR datasets generated
   * `PROD_REPL.CDM_SNAPSHOTS.WPR_STR_DATA_SNAPSHOTS`
   * `PROD_REPL.CDM_SNAPSHOTS.WPR_AIRBNB_DATA_SNAPSHOTS`
   * `PROD_REPL.CDM_SNAPSHOTS.WPR_EXPECTED_METRICS_BUILDING_SNAPSHOTS`
   * `PROD_REPL.CDM_SNAPSHOTS.GCM_RAMP_SONDER_DATA_SNAPSHOTS`
   

## Artifacts
-N/A-

## Idempotency
This job can be safely re-run as many times!
Each run will materialize tables afresh and replace current date in snapshot tables, hence has no risk with running as many times


## SLA times
The job is scheduled to run 6x daily i.e. every 4 hours.  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for day snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table


## Dependencies
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on external ingestion (STR, AirDNA `ally__raw_airdna_ingestion` ) and internal Flatbook data ingestion into Snowflake [ i.e. Fivetran `flatbook` sync & Airflow job `ally__flatbook_load`]


## Links
1. Asana: https://app.asana.com/0/1129395695739919/1199644576344710/f
2. Stakeholder: Georgia Mangham [ Performance Management - Revenue ]
