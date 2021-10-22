# strategic_fin_load

## Description
This job will load different tables for Strategic finance month end and quarter end reporting. 
Some tables are loaded based on month end snapshots and some tables are loaded based on month end and
month end + 1 (1st of next month) snapshot.

## Source
Database: PROD_REPL
Schemas: CORE_DATA_MODELS
         CDM_SNAPSHOTS

## Target
Database: DWH
Schema: STRATEGIC_FIN

## Artifacts
* DATA role is used to run this job.

## Idempotency
This job can be safely re-run since it is based on incremental strategy.
<<<<<<< HEAD
This job is scheduled to run at 16 UTC and hence should not fail during night time.
In case of any exception and night time failure it is ok to wait until morning to fix the job.
=======
>>>>>>> 31c745222f94fb13cf1f436c4e33f9b4d10553b8

## SLA times
The job is scheduled to run on 2nd day of the month. 

Job failure:
Since the job is scheduled to run based on DBT incremental strategy (max as_at_date), 
it won't load data for same day or any previous snapshot dates. Job can be rerun without impacting any previous load.

## Dependencies
None

## Links
* Metrics Definition: https://docs.google.com/spreadsheets/d/1gMoKXuFBPMwOHbEy-1lYYZBWy55ueExNEUTTHeTYyRs/edit#gid=1985977251
* PRD: https://docs.google.com/document/d/1XHUcB-Ek62DzIEPK94WQlymbGwwX9-2qBueAH4cK9QM/edit#heading=h.7v4lz8vpur2m