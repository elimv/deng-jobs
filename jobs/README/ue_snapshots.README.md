# ue_snapshots

## Description
This is to load the snapshot tables related to Unit Economics Dashboards owned by FP&A.
Dwonstream tableau reports that use the table `PROD_REPL.DASHBOARDS.DAILY_UNIT_ECONOMICS_SNAPSHOTS` are:
Override Rate Categories
Distribution Dashboard
Internal Revenue Dashboards

Note:
The following models have been removed from the job as they are no longer used or have any downstream dependency
Date of deleteion: 27th November 2023
Last commit hash: 1108418160dbcef777b9989e0583786606bcf71e

1. ue_model_hybrid_snapshots
2. unit_calendars_snapshots
3. unit_economic_transactions_snapshots
4. unit_economics_model_snapshots


## Source
1. Snowflake: Flatbook tables `PROD_REPL.FLATBOOK.<tables>`
2. Snowflake: Tables from DASHBOARD schema `unit_calendars`
   * `dashboards.unit_economic_transactions` : this is the consolidated output for unit economics transactions

## Target
UE Snapshot Tables 
    * `PROD_REPL.DASHBOARDS.DAILY_UNIT_ECONOMICS_SNAPSHOTS` 


## Artifacts
-N/A-

## Idempotency
This job is incremental load and no key is defined in the jobs/models. Since there is no unique key defined for incremental load, we have risk of having duplicate data for particular snapshot date.


## SLA times
The job is scheduled to run 1x daily i.e. 6:00 PM UTC.  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for day snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table


## Dependencies
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on external ingestion (STR, AirDNA `ally__raw_airdna_ingestion` ) and internal Flatbook data ingestion into Snowflake [ i.e. Fivetran `flatbook` sync & Airflow job `ally__flatbook_load`]


## Links
-N/A-
