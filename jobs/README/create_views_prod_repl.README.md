# create_views_prod_repl

## Description
This job is to automate the process of creating different views in PROD_REPL database.


1. This job will create views in different schemas in PROD_REPL.
2. Any change in underlying table will not cause any failure, since views will be recreated.
3. Any changes in the views can be tracked using git.

## Source
Sources for this job are tables from several sources/schemas.
    
## Target
Targets are different views in different schema

## Idempotency
This job can be safely re-run. No data load is performed as part of this job

## SLA times
The job is scheduled to run every four hours and the views created here is used in different reports/dashboards.

Job failure:
* Fix it ASAP since views created here might be used in different reports/dashboards.

## Dependencies
This job is not dependent on any other job.

## Links
* Asana Task for this effort: https://app.asana.com/0/1120245603832266/1200201120098437/f
* Data Enggineering Slack channel: #data-eng-team
