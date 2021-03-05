# rm_platform_flatbook_sync


## Description
Revenue Management Platform (RMP) helps stakeholders make pricing decisions. It relies on variety of data sources to enable reporting/analytics of Sonder unit prices across markets. These analytics further drive price actions workflows like rule based pricing, automating price changes, bumping prices based on events, supporting data science experiments etc. 
RMP user interface and automation workflows have a RDS (Postgres) database in backend. This job updates RMP RDS Postgres environment with datasets, and eventually syncs these transformed data into Snowflake RM_PLATFORM.RDS_SYNC.<tables> for further analysis  
Broadly this job does following 
1. ingests RDS (Postgres) Flatbook tables (BEN `inquiries`, `lease_inquiries`, `internal_holds`, CUF `buildings`, `cities`, `units` & internal pricing datasets `date_pricings`, `date_pricing_changes`) into RMP RDS (Postgres) also called `sonder-pricing-production` DB
2. performs SQL transforms driven by flatbook datasets in RMP RDS `sonder-pricing-production` ; these updated tables serve analytics and reporting usecases, also supporting pricing rule based automation workflows for RMP 
3. sync the transformed/ updated datasets into Snowflake for analysis


## Source
* Flatbook source Postgres RDS | DB Name: `d81cq7rd6tfo76` user: `read_only_user`
  * BEN `inquiries`, `lease_inquiries`, `internal_holds`
  * CUF `buildings`, `cities`, `units` 
  * internal pricing datasets `date_pricings`, `date_pricing_changes`
  * The pipeline tasks are driven/initiated by these latest updated datasets from Flatbook source

NOTE: The source data feed into RMP RDS is from the same Postgres-RDS-production DB instance that Fivetran syncs into Snowflake. RMP requires ~10 tables, so RMP RDS has these ~10 tables only, while count of tables in Snowflake `PROD_REPL.FLATBOOK_PUBLIC.<tables>` is 200+ tables  

* Additional datasets (other than Flatbook sourced ones) used in the transformations are sourced from Snowflake through `ally__rm_platform_rds_snowflake_sync` Airflow job and reside in `rm_platform` schema on RMP RDS `sonder-pricing-production`


## Target
* RMP RDS `sonder-pricing-production` schema `flatbook` : Flatbook synced tables
* RMP RDS `sonder-pricing-production` schema `rm_platform` : transformed datasets for RMP and automation
* Snowflake `RM_PLATFORM.RDS_SYNC.<tables>` : transformed datasets from RMP for stakeholder analysis 


## Artifacts
* Intermediate data files are written to and read from S3 while these are moved between Flatbook RDS -> RMP RDS -> Snowflake  
    * AWS Account: sonder-master (382627676829)
    * Role: okta-aws-engineer-read-write
    * Bucket: sonder-datalake-prod

* each run updates (i.e. deletes before insert) flatbook tables in RMP RDS `sonder-pricing-production` schema `flatbook`
    * task `flatbook-rds-source-sync`
    * tables
        * `flatbook.buildings`
        * `flatbook.cities`
        * `flatbook.units`
        * `flatbook.inquiries`
        * `flatbook.lease_inquiries`
        * `flatbook.internal_holds`
        * `flatbook.date_pricings`

* each run creates and updates (i.e. deletes before insert) transformed datasets in RMP RDS `sonder-pricing-production` schema `rm_platform`
    * task `booking-curves-transform`
    * tables
        * `rm_platform.active_units`
        * `rm_platform.airdna_cities`
    * task `occupancy-rates-transform`
    * tables
        * `rm_platform.occupancy_snapshots`
        * `rm_platform.unit_occupancy_calendar`
        * `demand360.d360_occupancy`     
    * task `occupancy-calendar-latest`
    * tables 
        * `rm_platform.uoc_latest`
    * tables
        * `rm_platform.small_segment_ltr_price_changes`
    * task `price-reduction-and-hold-adjustment-transform`
    * tables
        * `rm_platform.price_reduction_1`
        * `rm_platform.hold_adjustment`
    * Rebuild Table Indexes in RMP RDS after each table updates
        * The tables are used to serve reporting/analytic datasets and to support (rule based) automation workflows
        * To meet latency expectation with user experience and support automation workflows, each of the tables are indexed. Indexing is based on cardinality principles with database columns

* each run updates (i.e. deletes before insert) the above created transformed datasets into Snowflake `RM_PLATFORM.RDS_SYNC.<tables>`
    * task `rds-transforms-archive-to-snowflake`
    * tables
        * `RM_PLATFORM.RDS_SYNC.<tables>`
    * there are 2 types of datasets that are synced into Snowflake in this task
        * transformed tables in RDS (like `rm_platform.unit_occupancy_calendar`)
        * pricing app also generates datasets around automation, price rules, rates, etc (like `public.rates`)
            * ex `public.flipper_rules` `public.rates` `public.rate_capabilities` `public.fplos_logs` _and more..._ 
            * this task syncs these tables into `RM_PLATFORM.RDS_SYNC.<tables>` _( all of these tables get synced to this Snowflake schema )_ 


## Idempotency
This job can be safely re-run as many times!
Each run will replace existing snapshot dates in target environments, hence has no risk with running as many times


## SLA times
The job is scheduled to run 6x daily i.e. every 4 hours  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for day snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in RMP RDS & Snowflake environments (after manually fetching the datasets from the envs) to result in the final tables in RMP RDS and Snowflake
* Multiple simultaneous runs of the same task can affect index rebuild operations for the same table in either of runs
* There has been occasional instances where RMP UI/automation workflows have timed out/ erred due to long running/ conflicting indexing operations. This results in db locks which needs to be removed for restoring normalcy (refer "Links" for remediation steps)


## Dependencies
This job doesn't have any dependency with any job. However, datasets used in the RMP RDS transformation are updated through `ally__rm_platform_rds_snowflake_sync` airflow job. Both these jobs should be running fine for RMP RDS datasets to be fresh/accurate


## Links
* RMP Data Layer Documentation: https://docs.google.com/document/d/19c09h14K6KNAntT8cY-cToKJG9snk3WjzHxeBaMzoFQ/edit#heading=h.8sjs6xadn82t
* Postgres DB Lock removal steps: https://sonder.help/en/Engineering/Data/oncall/postgres-db-lock
* Pricing Slack channels: #pricing-tech #rmp_announcements #rmp-bugs
