# flatbook_load

## Description

This job performs below tasks in sequence
1. Create flatbook views in FLATBOOK schema in Snowflake with `_FIVETRAN_DELETED=FALSE`
2. Load CORE_DATA_MODELS
3. Create Snapshot for CORE_DATA_MODELS table in CDM_SNAPSHOTS. This loads a copy of CDM tables to snapshot tables with snapshot date. 


## Source

1. Snowflake: Flatbook tables `PROD_REPL.FLATBOOK_PUBLIC.<tables>`
2. For CDM load we have different sources:
   * Netsuite Tables : `PROD_REPL.NETSUITE.<tables>`, `PROD_REPL.NETSUITE_PUBLIC.<tables>`, `PROD_REPL.netsuite_modeled.<tables>` 
   * Flatbook tables : `PROD_REPL.FLATBOOK.<tables>`, `PROD_REPL.FLATBOOK_PUBLIC.<tables>`
   * Panoram Tables : `PROD_REPL.panorama_public.<tables>` 
   * Salesforce Tables : `PROD_REPL.salesforce.<tables>` 
     We are adding new sources as we move more models to CDM

3. For CDM Snapshot load source is CDM Tables `PROD_REPL.CORE_DATA_MODELS.<tables>`


## Target
1. Flatbook Views `PROD_REPL.FLATBOOK.<views>`
2. CDM Tables `PROD_REPL.CORE_DATA_MODELS.<tables>`
3. CDM Snapshot Tables `PROD_REPL.CDM_SNAPSHOTS.<tables>`


## Artifacts
-N/A-

## Idempotency
This job can be safely re-run as many times!
Each run will materialize tables afresh and replace current date in snapshot tables, hence has no risk with running as many times


## SLA times
The job is scheduled to run 12x daily i.e. every 2 hours.  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for day snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table


## Dependencies
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on external ingestion (STR, AirDNA `ally__raw_airdna_ingestion` ) and internal Flatbook data ingestion into Snowflake [ i.e. Fivetran `flatbook` sync ]


## Links
-N/A-
