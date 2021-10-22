# anaplan_finance_reporting_load

## Description
This job is to load cleaned and transformed data from Anaplan raw tables for reporting purpose.


1. This job creates tables in PROD_REPL.ANAPLAN.
2. This job is used to transform and pivot some of the columns in raw data and also add filters to control cost.
3. SYSADMIN role is used to run the job because we need to maintain restricted access to this schema.
4. Also read access is granted only to READONLY_PRIVILEGED role in Snowflake.

## Source
Sources for this job are raw tables in PROD_REPL.ANAPLAN schema.
    
## Target
Targets are transformed table in PROD_REPL.ANAPLAN schema.

## Idempotency
This job can be re-run in case of any failure as it truncates and reload the data.
Any night time failure can be handled later in the day.

## SLA times
The job is scheduled to run every six hours.

Job failure:
* Many financial reporting and forecasting will depend upon accuracy of these tables and hence we need to fix
 ASAP to maintain the freshness of the data.

## Dependencies
This job is not dependent on any other job.

## Links
* Asana Task for this effort: https://app.asana.com/0/1200556039051844/1200894832094169/f
* Data Engineering Slack channel: #data-eng-team
* PRD: https://docs.google.com/document/d/1-do-nRti6kdRewoAjIUgZwKuQndfgmBO4_aCwhLz6c0/edit#


