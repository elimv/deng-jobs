# rm_platform_price_elasticity_experiment

## Description
Revenue Management Platform (RMP) helps stakeholders make pricing decisions. It relies on variety of data sources to enable reporting/analytics of Sonder unit prices across markets. These analytics further drive price actions workflows like rule based pricing, automating price changes, bumping prices based on events, supporting data science experiments etc. 
RMP user interface and automation workflows have a RDS (Postgres) database in backend. This job helps in producing/updating tables to support price elasticity experiment. RMP RDS Postgres environment is synced with input datasets, transformations run on these inputs to produce a unit-price-calendar which is applied per experiment routine and eventually syncs these output transformations and input data into Snowflake RM_PLATFORM.RDS_SYNC.<tables> for analysis
This job does following
1. copies experiment input datasets from Snowflake to RMP RDS
2. archives in Snowflake datasets synced into RMP RDS (in #1)
3. produces output unit-price-dataset in RMP RDS based on experiment inputs, flatbook source tables, derived occupancy tables
4. archives in Snowflake datasets transformed in RMP RDS (in #3)

## Source
1. Snowflake dataset synced to RMP RDS `RM_PLATFORM_DEV.RM_PLATFORM.Q4_PRICE_ELASTICITY_TEST`
2. Snowflake dataset synced to RMP RDS `RM_PLATFORM.RM_PLATFORM.COMP_PRICE_RATIO_AUTOMATION`
3. flatbook synced tables in RMP RDS, derived occupancy tables in RMP RDS

## Target
* RMP RDS Postgres 
    * DB `sonder-pricing-production` 
    * Schema `rm_platform` 
    * Table `price_elasticity_experiment`
* Snowflake `RM_PLATFORM.RDS_SYNC.<tables>`
    * tables 
        * `PRICE_ELASTICITY_EXPERIMENT` 
        * `PRICE_ELASTICITY_INPUT`    


## Artifacts
-N/A-


## Idempotency
This job can be safely re-run as many times!
Each run will replace existing snapshot dates in target environments, hence has no risk with running as many times


## SLA times
The job is scheduled to run 1x daily  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for daily snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table which needs to be exported to RMP RDS for automation workflows
* Failure impacts automation workflows (i.e. price resets or changes will not happen)


## Dependencies
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on internal Flatbook data ingestion into RMP RDS [ i.e. job `ally__rm_platform_rds_flatbook_sync` task `flatbook-rds-source-sync` ] and sync of Snowflake datasets into RMP RDS [ i.e. job `ally__rm_platform_rds_snowflake_sync` ]


## Links
* RMP Data Layer Documentation: https://docs.google.com/document/d/19c09h14K6KNAntT8cY-cToKJG9snk3WjzHxeBaMzoFQ/edit#heading=h.8sjs6xadn82t
* Price Elasticity Experiment 
    * asana https://app.asana.com/0/1194747733560740/1199179688035303/f
    * proposal documentation https://docs.google.com/document/d/1bZb07mivU5sYoUMGltoglWdnzqZ70F2B5tv1w4lv0H4/edit
* Pricing Slack channels: #pricing-tech #rmp_announcements #rmp-bugs
* Impacted Stakeholders: Jacob Kim [ Data Science ] | Dhruv Tyagi [ Revenue ] | Saif Mehyar [ Revenue ]
