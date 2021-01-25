# rm_platform_precompute_snowflake

## Description
Once-upon-a-time-until-2020-Q1 "not-so-long-ago" RMP had Snowflake as backend DB. This was not ideal, but served its purpose with rendering precomputed comp datasets on RMP UI (hence the name). This pipeline no longer serves RMP UI, since the data store is now RDS Postgres environment.
This pipeline generates datasets that were serving RMP earlier. Datasets produced by this pipeline serve stakeholder reports/dashboards and are synced into RMP RDS Postgres env for processing and consumption


## Source
1. Snowflake Flatbook internal data `PROD_REPL.FLATBOOK.<tables>`
2. Snowflake AirBnB data `DWH.AIRDNA.<tables>`
3. Snowflake Hotel data  `DWH.RATEGAIN.<tables>`


## Target
Snowflake `RM_PLATFORM.RM_PLATFORM.<tables>`


## Artifacts
-N/A-


## Idempotency
This job can be safely re-run as many times!
Each run will create the tables afresh, hence has no risk with running as many times


## SLA times
The job is scheduled to run 1x daily  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for daily snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table


## Dependencies
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on external ingestion (Rategain, AirDNA `ally__raw_airdna_ingestion` ) and internal Flatbook data ingestion into Snowflake [ i.e. Fivetran `flatbook` sync & Airflow job `ally__flatbook_load`]


## Links
* RMP Data Layer Documentation: https://docs.google.com/document/d/19c09h14K6KNAntT8cY-cToKJG9snk3WjzHxeBaMzoFQ/edit#heading=h.8sjs6xadn82t
