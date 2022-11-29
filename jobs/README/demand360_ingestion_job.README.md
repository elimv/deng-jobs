# demand360_ingestion_job

## Description
TravelClick is data provider for aggregated compset `Demand360` data. D360 provides compset data
* Forward-looking and historical occupancy snapshots
* Historical Revenue data for past target-dates
* Breaks out bookings by channel and market-segment (discount, corporate, group,etc.)
* Historical capacity data for hotels to track unit growth
* Group-hold/block data to understand committed holds vs. total sold

This job is for ingestion of D360 datasets. Broadly this job ingests 6 different datasets following tasks
* `Task 1` Ingest files from TravelCLick-D360 sftp host to S3 `demand360-ingestion-sftp-to-s3`
* `Task 2` Load csv-data-files S3 to Snowflake `demand360-ingestion-s3-to-snowflake`
* `Task 3` Format (date) fields in Snowflake tables `demand360-update-snowflake-capacity-format-date` 
* `Task 4` Export data from Snowflake to RMP-Pricing-RDS `demand360-snowflake-to-rds-pricing`
* `Task 5` Mark files in TravelCLick-D360 sftp host as *'processed'* `demand360-s3-to-sftp-archival`

* D360 aggregates data (from hospitality / real estate providers) resulting in compset metrics. Internal Sonder data feeds are sent to D360 through the sftp-upload job `ally__demand360_pipeline_upload_sftp`

## Source
* Files in TravelClick SFTP Host `sftp.travelclick.com` 
  * files are 6 different datasets, each mapped to a corresponding table
  * file names 
    * ```{subscription id}_proplus_capacity_{date}_{time}.csv```
    * ```{subscription id}_proplus_compset_{date}_{time}.csv```
    * ```{subscription id}_proplus_group_{date}_{time}.csv```
    * ```{subscription id}_proplus_group_h_{date}_{time}.csv```
    * ```{subscription id}_proplus_standard_{date}_{time}.csv```
    * ```{subscription id}_proplus_standard_h_{date}_{time}.csv```
    * files with *"_h"* (ex- group_h_*) are the "historical" files referring to same week of year metrics in prior year.


## Target
* `Task 1` `demand360-ingestion-sftp-to-s3` **S3 path** 
  * `s3://sonder-datalake-production/demand360/<dataset>`
* `Task 2` `demand360-ingestion-s3-to-snowflake` **Snowflake** *db.schema.table*
  * `DWH.DEMAND360.CAPACITY`  
  * `DWH.DEMAND360.COMPSET`
  * `DWH.DEMAND360.FILE_GROUP`
  * `DWH.DEMAND360.FILE_GROUP_H`
  * `DWH.DEMAND360.STANDARD`
  * `DWH.DEMAND360.STANDARD_H`
* `Task 4` `demand360-snowflake-to-rds-pricing` **RMP-Pricing-RDS** 
  * *db instance* `sonder-pricing-production`
  * *schema.table*
    * `demand360.capacity`
    * `demand360.compset`
    * `demand360.file_group`
    * `demand360.file_group_h`
    * `demand360.standard`
    * `demand360.standard_h`
* `Task 5` `demand360-s3-to-sftp-archival` **TravelClick SFTP Host**
  * *hostname* `sftp.travelclick.com`
  * *directory path* `/Demand/archived` 


## Artifacts
* Intermediate data files are written to and read from S3 while these are moved between Snowflake -> RMP RDS -> Snowflake `RM_PLATFORM.RDS_SYNC.<tables>` 
    * AWS Account: `sonder-prod-data (078794231609)`
    * Role: `okta-aws-engineer-read-write`
    * Bucket: `sonder-datalake-production`
    * Sub-directory: `demand360`
* `Task 1` `demand360-ingestion-sftp-to-s3` 
    * copy files from sftp host to S3 target `s3://sonder-datalake-production/demand360/<files>`
* `Task 2` `demand360-ingestion-s3-to-snowflake` 
    * copy files S3 to Snowflake tables `DWH.DEMAND360.<tables>`
* `Task 3` `demand360-update-snowflake-capacity-format-date` 
    * format dates for `DWH.DEMAND360.CAPACITY` Snowflake table
* `Task 4` `demand360-snowflake-to-rds-pricing` 
    * Sync Snowflake `DWH.DEMAND360.<tables>` to RMP-Pricing-RDS `demand360.<tables>`
* `Task 5` `demand360-s3-to-sftp-archival` 
    * copy files from S3 to sftp host `*/archived/` directory 


## Idempotency
This job can be safely re-run as many times! Each run consumes new files in host into S3 and then updates Snowflake and RDS tables and finally marks the processed files in the source host. 
* So, if there are new files in the sftp host to process then this sequence of steps will be followed in each run
* if there are no new files to process, 
    * `Task 1` has nothing to process into S3, there is no file in S3 to be loaded 
    * `Task 2` no files to process in S3 load to Snowflake
    * `Task 3` there will no records in capacity table with unformatted dates, transform produces 0 rows to-be-formatted
    * `Task 4` 0 rows to export to RMP-Pricing-RDS
    * `Task 5` no files in S3 to be copied to sftp


## SLA times
The job is scheduled to run 2x weekly i.e. every Wed and Fri.   

Job failure:
* Fix before next ingestion schedule i.e. Wed / Fri


## Dependencies
This job doesn't have any dependency with any job. 


## Links
* D360 aggregates data (from hospitality / real estate providers) resulting in compset metrics. Internal Sonder data feeds are sent to D360 through the sftp-upload job `ally__demand360_pipeline_upload_sftp`
* *RMP is a consumer of D360 dataset* RMP Data Layer Documentation: https://docs.google.com/document/d/19c09h14K6KNAntT8cY-cToKJG9snk3WjzHxeBaMzoFQ/edit#heading=h.8sjs6xadn82t
* *For critical delays in D360 ingestion* 
  * Pricing Slack channels: #pricing-tech #rmp_announcements #rmp-bugs
  * Analytics #ask-analytics
* Data Specifications
  * *Data Dictionary* https://docs.google.com/document/d/1XecokTjB4hRXrPnJ5Zc5aOm56cdv30dGXaojVp1CPIY/edit#
  * *D360 Data Specs from TravelClick* https://docs.google.com/document/d/1GngB4P2SOnjNgpeoAwdlFicso6OgrEOvegQXJjlY0Lc/edit#bookmark=id.gjdgxs
