# demand360_upload

## Description
TravelClick is data provider for aggregated compset `Demand360` data. We provide our i.e. Sonder data to D360 through this job.
This job is for uploading Sonder internal data to D360 sftp host. Broadly this job send 3 datasets to D360 daily, and stores a copy of the submitted datasets in S3 `s3://sonder-ds-team/`

* D360 aggregates data (from providers like Sonder) resulting in compset metrics which we consume through the ingestion job `ally__demand360_ingestion`

## Source
* Internal Flatbook transformed datasets from Snowflake tables
    * `PROD_REPL.FLATBOOK.<tables>`
    * `PROD_REPL.DASHBOARDS.<tables>`
    * `PROD_REPL.CORE_DATA_MODELS.<tables>`
* These tables are used in sql query. The files sent are 3 different datasets, each mapped to a corresponding sql query
    * `group_feed`
    * `property_feed`
    * `reservation_feed`

    
## Target
`.dat` file upload in TravelClick SFTP Host `sftp.travelclick.com`


## Artifacts
* Intermediate data files are written to and read from S3 while these are moved between Snowflake -> RMP RDS -> Snowflake `RM_PLATFORM.RDS_SYNC.<tables>` 
    * AWS Account `sonder-prod-data (078794231609)`
    * Role `okta-aws-engineer-read-write`
    * Bucket `sonder-ds-team`
    * Sub-folder `demand360_upload` `demand360_archive`


## Idempotency
This job can be safely re-run as many times! Each run will upload 3 files in D360 sftp host. For multiple runs daily, the daily date file gets overwritten


## SLA times
The job is scheduled to run daily

Job failure:
* Fix before next schedule
* When we miss sending file within schedule, the next Demand360 data we receive from TravelClick will not include Sonder data in the aggregated metrics.


## Dependencies
This job doesn't have any dependency with respect to job run. However from data aspect, datasets uploaded to D360 would be inaccurate if job `ally__flatbook_load` had issues because the data in the following Snowflake schemas would be inaccurate/stale: 
- `PROD_REPL.FLATBOOK_PUBLIC.<tables>`
- `PROD_REPL.FLATBOOK.<tables>`
- `PROD_REPL.CORE_DATA_MODELS.<tables>`
- `PROD_REPL.CDM_SNAPSHOTS.<tables>`

## Links
* D360 aggregates data (from providers like Sonder) resulting in compset metrics which we consume through the ingestion job `ally__demand360_ingestion`
* *RMP is a consumer of D360 dataset* RMP Data Layer Documentation: https://docs.google.com/document/d/19c09h14K6KNAntT8cY-cToKJG9snk3WjzHxeBaMzoFQ/edit#heading=h.8sjs6xadn82t
* Data Specifications
  * *Data Dictionary* https://docs.google.com/document/d/1XecokTjB4hRXrPnJ5Zc5aOm56cdv30dGXaojVp1CPIY/edit#
  * *D360 Data Specs from TravelClick* https://docs.google.com/document/d/1GngB4P2SOnjNgpeoAwdlFicso6OgrEOvegQXJjlY0Lc/edit#bookmark=id.gjdgxs
