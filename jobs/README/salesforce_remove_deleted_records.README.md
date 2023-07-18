# salesforce_remove_deleted_records

## Description
This job deletes records from Fivetran ingested Salesforce tables that are flagged for deletion. Specifically, rows are deleted that meet the following condition in the tables: "is_delete = TRUE"

The DATA role and PROD_ETL warehouse are used to run this job

## Target
Databases: PROD_REPL / PROD_REPL_STAGE / PROD_REPL (depending on the environment)
Schema: SALESFORCE
Tables: CASE, ACCOUNT, MESSAGING_SESSION

## Idempotency
This job can be safely re-run 

## SLA times
The job is scheduled to run every 6 hours. In the event of failure, the job has a priority of P3 and should be fixed and successfully rerun within 72 hours.

Job failure:
In the event of a failure, the job can be rerun without impacting any previous load.

## Dependencies
None

## Links
* N/A