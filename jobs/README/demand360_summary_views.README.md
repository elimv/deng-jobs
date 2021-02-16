# demand360_summary_views

## Description
TravelClick is data provider for aggregated compset `Demand360` data
* D360 aggregates data from multiple providers resulting in compset metrics 
    * We send internal data to D360 through sftp-upload job `ally__demand360_pipeline_upload_sftp`
    * We consume aggregated compset data feeds through the ingestion job `ally__demand360_ingestion`
    
This job is for sql transforms using dbt using D360 tables

## Source
* Snowflake *db.schema.table*
  * `DWH.DEMAND360.CAPACITY`  
  * `DWH.DEMAND360.COMPSET`
  * `DWH.DEMAND360.FILE_GROUP`
  * `DWH.DEMAND360.FILE_GROUP_H`
  * `DWH.DEMAND360.STANDARD`
  * `DWH.DEMAND360.STANDARD_H`
  * `PROD_REPL.FLATBOOK.BUILDINGS`
  * `PROD_REPL.FLATBOOK.CITIES`  

    
## Target
* Snowflake *db.schema.table*
  * `DWH.DEMAND360.D360_PROPERTIES`  
  * `DWH.DEMAND360.HOTEL_OCCUPANCY_SNAPSHOT`


## Artifacts
This is dbt job. SQL query produces the materialzed table as a dbt model output

## Idempotency
This job can be safely re-run as many times! 

## SLA times
The job is scheduled to run 4x daily i.e. every 6 hours

Job failure:
* Fix before next schedule
* The materialized views feed into RMP app and SLT dashboards 

## Dependencies
This job depends on data loaded by the flatbook ingestion `ally__flatbook_load` and demand360 ingestion job `ally__demand360_ingestion` jobs. The materialized views this job creates in Snowflake (that serves RMP app and SLT dashboards) will show stale results if there have been issues with these parent jobs.


## Links
* D360 aggregates data from multiple providers resulting in compset metrics 
    * We send internal data to D360 through sftp-upload job `ally__demand360_pipeline_upload_sftp`
    * We consume aggregated compset data feeds through the ingestion job `ally__demand360_ingestion`
* Data Specifications
  * *Data Dictionary* https://docs.google.com/document/d/1XecokTjB4hRXrPnJ5Zc5aOm56cdv30dGXaojVp1CPIY/edit#
  * *D360 Data Specs from TravelClick* https://docs.google.com/document/d/1GngB4P2SOnjNgpeoAwdlFicso6OgrEOvegQXJjlY0Lc/edit#bookmark=id.gjdgxs
