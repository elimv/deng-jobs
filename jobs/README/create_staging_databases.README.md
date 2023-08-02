# create_staging_databases

## Description
This job clone DWH_STAGE database from DWH and Clone list of schemas from PROD_REPL to PROD_REPL_STAGE. This runs every friday night to make sure that staging databases are upto date with transactions happened in production. This job have two stages:

## Note:
This job has been updated to ignore the grants in the ML category since their `SHOW` vs `GRANT` syntax is broken.
Rather than making a special case for handling them, they are being removed sicne they are not being used.

1. create_prod_repl_stage: This clones schemas from PROD_REPL to PROD_REPL_STAGE. It also makes sure that all the grants for schemas are same as production schema grants.
2. create_dwh_stage: This clones DWH database to DWH_STAGE. It also makes sure that DWH_STAGE have same grants and privileges as DWH.
3. Off in staging airflow
   On in prod airflow
## Source
PROD_REPL
DWH

## Target
Database: PROD_REPL_STAGE
Schemas: CORE_DATA_MODELS,
         CORE_DATA_MODELS_STAGING,
       CDM_SNAPSHOTS,
       CDM_SNAPSHOTS_STAGING,
       DASHBOARDS,
       DASHBOARDS_STAGING,
       FLATBOOK,
       FLATBOOK_PUBLIC,
       NETSUITE,
       NETSUITE_PUBLIC,
         NETSUITE_MODELED,
         BACKBONE_PUBLIC,
         OTAUTOMATE_PUBLIC,
         UTILS

Database: DWH_STAGE
Schemas: All

## Artifacts
* SYSADMIN role is used to run this job.
* New schemas can be added to schema list in create_prod_repl_stage.py in future if cloning to staging is required.


## Idempotency
This job can be safely re-run.

## SLA times
The job is scheduled to run once per week, and the results are not urgently required. Only impact is staging data will not be updated with latest production transactions.

Job failure:
* Fix within a day or two

## Dependencies
None

## Links
* Documentation: https://docs.google.com/document/d/1qUhqiqx0Zdt9kRJMpvbY7VLY9kxXdljsXiqJl1Zq9Ps/edit
