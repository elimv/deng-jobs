# booking_curve_health_scores

## Description
this job creates booking curves for analysis by Revenue team  

## Source
1. Snowflake: Covid Booking Progress `RM_PLATFORM.RM_PLATFORM.COVID_BOOKING_PROGRESS` `RM_PLATFORM.RM_PLATFORM.TARGET_OCC_RATE`
2. Snowflake: AirDNA Occupancy `RM_PLATFORM.RM_PLATFORM.YOY_AIRDNA_OCCUPANCY_CHANGE`
3. Snowflake: Unit Occupancy Calendar `RM_PLATFORM.RM_PLATFORM.UNIT_OCCUPANCY_CALENDAR`
4. Snowflake: CDM tables `PROD_REPL.CORE_DATA_MODELS.<tables>` `PROD_REPL.CDM_SNAPSHOTS.<tables>`

## Target
Health Score datasets
   * `RM_PLATFORM.RM_PLATFORM.HSBDC_STAGING`
   * `RM_PLATFORM.RM_PLATFORM.HEALTH_SCORES_COVID`

    _ HSBDC : Health Score By DBA Covid _  
   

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
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on these jobs to have run successfully
* external data ingestion [ AirDNA `ally__raw_airdna_ingestion` ] 
* internal data Flatbook and CDM [ i.e. Fivetran `flatbook` sync & Airflow job `ally__flatbook_load`]
* RMP job [ Snowflake transforms `ally__rm_platform_snowflake_precompute`] 


## Links
1. For delays beyond a day keep stakeholders informed - Saif Mehyar, Allie Woodhourse, Matthew Rohr [ Revenue Management]

