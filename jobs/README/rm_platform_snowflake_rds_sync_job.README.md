# rm_platform_snowflake_rds_sync_job

## Description
Revenue Management Platform (RMP) helps stakeholders make pricing decisions. It relies on variety of data sources to enable reporting/analytics of Sonder unit prices across markets. These analytics further drive price actions workflows like rule based pricing, automating price changes, bumping prices based on events, supporting data science experiments etc. 
RMP user interface and automation workflows have a RDS (Postgres) database in backend. This job updates RMP RDS Postgres environment with Snowflake datasets and also archives these into Snowflake RM_PLATFORM.RDS_SYNC.<tables> for further analysis. Snowflake datasets that are updated into RMP RDS Postgres help provide compset metrics (airbnb units, expedia hotel, demand360 aggregates) for RMP dashboards and automation workflows.  
Broadly this job does following 
1. Syncs datasets from Snowflake into RMP RDS Postgres (these datasets serve RMP UI, and help in RMP RDS transformation tasks `ally__rm_platform_rds_flatbook_sync` which also power RMP UI and cater to automation workflows)
2. Archive copy of the dataset being synced into RMP RDS in Snowflake for further analysis


## Source
Snowflake datasets that are synced to RMP RDS
* unit-level-revenue-dataset from Core Data Models  `CDM: PROD_REPL.CORE_DATA_MODELS.AGG_UNIT_ECONOMICS_*`
* hotel-rates from Expedia `Rategain: DWH.RATEGAIN.<tables>`
* unit-availability-calendars from Airbnb `AirDNA: DWH.AIRDNA.<tables>`
* unit-properties from Airbnb `AirDNA: DWH.AIRDNA.<tables>`
* historic-bookings from Airbnb `AirDNA: DWH.AIRDNA.<tables>`
* yoy-occupancy-change from Airbnb `AirDNA: DWH.AIRDNA.<tables>`
* aggregated-comp-metrics from Demand360 `TravelClick: DWH.DEMAND360.<tables>`
* Manually maintained datasets, mappings, etc (ex `RM_PLATFORM.RM_PLATFORM.TARGET_OCC_RATE` `RM_PLATFORM.RM_PLATFORM.RMP_ITEM_LIST`)


## Target
* RMP RDS `sonder-pricing-production` schema `rm_platform` `demand360` `rategain` synced datasets for RMP downstream consumption
* Snowflake `RM_PLATFORM.RDS_SYNC.<tables>` : datasets that are synced to RMP RDS are archived here for stakeholder analysis 


## Artifacts
* Intermediate data files are written to and read from S3 while these are moved between Snowflake -> RMP RDS -> Snowflake `RM_PLATFORM.RDS_SYNC.<tables>` 
    * AWS Account: sonder-master (382627676829)
    * Role: okta-aws-engineer-read-write
    * Bucket: sonder-datalake-prod
* task `snowflake-archive-extracts-to-rds-sync-schema` 
    * archives all the Snowflake datasets to Snowflake `RM_PLATFORM.RDS_SYNC.<tables>`
* task `snowflake-cdm-agg-daily-unit-economics`
    * syncs Snowflake CDM Revenue datasets to RDS `rm_platform.cdm_agg_ue_daily`
    * task `dq-null-check-cdm-agg-ue-daily` data quality check (using Great Expectations) on the CDM Snowflake dataset
    * for the dataset to be synced into Snowflake, it is mandatory that the dq check passes
* All other tasks sync tables from Snowflake to RMP RDS (with S3 as intermediate landing zone)     


## Idempotency
This job can be safely re-run as many times!
Each run will replace existing snapshot dates in target environments, hence has no risk with running as many times


## SLA times
The job is scheduled to run 2x daily i.e. every 12 hours  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for day snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in RMP RDS & Snowflake environments (after manually fetching the datasets from the envs) to result in the final tables in RMP RDS and Snowflake
* Multiple simultaneous runs of the same task can affect index rebuild operations for the same table in either of runs
* There has been occasional instances where RMP UI/automation workflows have timed out/ erred due to long running/ conflicting indexing operations. This results in db locks which needs to be removed for restoring normalcy (refer "Links" for remediation steps)


## Dependencies
This job doesn't have any dependency with any job. However, datasets used in the RMP RDS transformation job `ally__rm_platform_rds_flatbook_sync` are updated through this airflow job. Both these jobs should be running fine for RMP RDS datasets to be fresh/accurate


## Links
* RMP Data Layer Documentation: https://docs.google.com/document/d/19c09h14K6KNAntT8cY-cToKJG9snk3WjzHxeBaMzoFQ/edit#heading=h.8sjs6xadn82t
* Postgres DB Lock removal steps: https://sonder.help/en/Engineering/Data/oncall/postgres-db-lock
* Pricing Slack channels: #pricing-tech #rmp_announcements #rmp-bugs
