# strategic_fin_load

## Description
This job will load different tables for Strategic finance month end and quarter end reporting. 
Some tables are loaded based on month end snapshots and some tables are loaded based on month end and
month end + 1 (1st of next month) snapshot.


1. create_prod_repl_stage: This clones schemas from PROD_REPL to PROD_REPL_STAGE. It also makes sure that all the grants for schemas are same as production schema grants.
2. create_dwh_stage: This clones DWH database to DWH_STAGE. It also makes sure that DWH_STAGE have same grants and privileges as DWH.
3. Off in staging airflow
   On in prod airflow

## Source
PROD_REPL
CORE_DATA_MODELS
CDM_SNAPSHOTS

## Target
Database: DWH
Schemas: STRATEGIC_FIN

## Artifacts
* DATA role is used to run this job.
* 


## Idempotency
This job can be safely re-run since it is based on incremental strategy.

## SLA times
The job is scheduled to run on 1st and 2nd day of the month. 
1st day of the month will load data for the previous month based on that month end snapshot.
2nd day of the month will load data for previous month based on 1st of current month snapshot date.

Job failure:
* key_operating_metrics_monthly_snapshots, building_bookable_nights_monthly_snapshots


## Dependencies
None

## Links
* Metrics Definition: https://docs.google.com/spreadsheets/d/1gMoKXuFBPMwOHbEy-1lYYZBWy55ueExNEUTTHeTYyRs/edit#gid=1985977251
* PRD: https://docs.google.com/document/d/1XHUcB-Ek62DzIEPK94WQlymbGwwX9-2qBueAH4cK9QM/edit#heading=h.7v4lz8vpur2m