# salesforce_remove_deleted_records

## Description
This job deletes records from Fivetran ingested Salesforce tables that are flagged for deletion. Specifically, rows are deleted that meet the following condition in the tables: "is_delete = TRUE"


## Target
Database: PROD_REPL_DB
Schema: SALESFORCE
Tables: CASE, ACCOUNT, MESSAGING_SESSION

## Artifacts
* The DATA role and PROD_ETL warehouse are used to run this job

## Idempotency
This job can be safely re-run 

## SLA times
The job is scheduled to run daily, every 6 hours

Job failure:
In the event of a failure,the job can be rerun without impacting any previous load.

## Dependencies
None

## Links
* -N/A