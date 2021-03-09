# flatbook_load

## Description

This job performs below tasks in sequence
1. transform tables in `PROD_REPL.FLATBOOK_PUBLIC.<tables>` schema (Fivetran ingestion schema) to views in `PROD_REPL.FLATBOOK_PUBLIC.<tables>` schema in Snowflake
2. create modeled tables `PROD_REPL.CORE_DATA_MODELS.<tables>`
3. create snapshots for modeled tables in `PROD_REPL.CORE_DATA_MODELS.<tables>` as snapshot tables in `PROD_REPL.CDM_SNAPSHOTS.<tables>`
4. add clusters to _some_ tables for query latency improvements  

## Source

1. for creating **FLATBOOK** schema source is `PROD_REPL.FLATBOOK_PUBLIC.<tables>` _this schema is populated by Fivetran_
2. for CDM load we have different sources:
   * netsuite tables `PROD_REPL.NETSUITE_PUBLIC.<tables>`, `PROD_REPL.NETSUITE_MODELED.<tables>` 
   * flatbook tables `PROD_REPL.FLATBOOK.<tables>`
   * panorama tables `PROD_REPL.PANORAMA_PUBLIC.<tables>` 
   * salesforce tables `PROD_REPL.SALESFORCE.<tables>`
3. for snapshots load source is CDM Tables `PROD_REPL.CORE_DATA_MODELS.<tables>`


## Target
1. FLATBOOK updated tables `PROD_REPL.FLATBOOK.<views>`
2. CDM modeled datasets `PROD_REPL.CORE_DATA_MODELS.<tables>`
3. CDM snapshot tables `PROD_REPL.CDM_SNAPSHOTS.<tables>`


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
This job doesn't have any job level dependency. However, accuracy of the target tables is dependent on Fivetran based ingestion into Snowflake. Internal Flatbook data ingestion into Snowflake happens every 2 hours (even numbered UTC hours) through Fivetran, this job runs every 2 hours (odd numbered UTC hours) to ensure 1 hour lag from Fivetran updates


## Links
1. This job updates datasets that has SLT as one of the key audiences. FP&A, Revenue, Analytics are key stakeholders who need to be informed for delays with this job
2. Fivetran `flatbook` connector https://fivetran.com/dashboard/connectors/postgres_rds/flatbook
