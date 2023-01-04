# anaplan_ingestion_and_finance_reporting_load

## Description
This job is split into two parts:
1. ingest anaplan data from s3 into the Anaplan raw tables
2. load cleaned and transformed data from Anaplan raw tables into the final table for reporting purpose.

1. Hossein (FP&A team) loads the file into the anaplan s3 bucket i.e anaplan-integration in `sonder-prod (382627676829)` account daily by the end of day.
Production: s3://anaplan-integration/anaplan/EXPORT_FROM_ANAPLAN/
Stage/Dev: s3://anaplan-integration/anaplan/EXPORT_FROM_ANAPLAN_DEV/
2. Using the data ingestion framework the csv files from s3 are loaded into Anaplan raw tables i.e PROD_REPL.ANAPLAN_INGESTION.
3. Once the data is ingested, this job creates incremental tables, transforms and loads the modeled data in PROD_REPL.ANAPLAN.
4. Transformations contains pivot on some of the columns and also add filters to control cost.
5. SYSADMIN role is used to run the job because we need to maintain restricted access to this schema.
6. Also read access is granted only to READONLY_PRIVILEGED role in Snowflake.
7. Incremental data is loaded in PROD_REPL.ANAPLAN_INCREMENTAL and final transformed data is loaded into PROD_REPL.ANAPLAN
8. Some tables are made public so that they can be Accessible to the rest of the company. Such tables have added suffix "_PUBLIC", eg: PROD_REPL.ANAPLAN.INCOME_STATEMENT_BUILDING_PNL_PUBLIC

## Source
Source for anaplan data is the s3 bucket i.e anaplan-integration in `sonder-prod (382627676829)` account
Production: s3://anaplan-integration/anaplan/EXPORT_FROM_ANAPLAN/
Stage/Dev: s3://anaplan-integration/anaplan/EXPORT_FROM_ANAPLAN_DEV/
Sources for this job are raw tables in PROD_REPL.ANAPLAN_INGESTION schema.
    
## Target
Targets are transformed table in PROD_REPL.ANAPLAN schema.

## Idempotency
This job can be re-run in case of any failure as it truncates and reload the data.
Any night time failure can be handled later in the day.

## SLA times
The job is scheduled to run once at 8 AM EST i.e 1 PM UTC

Job failure:
* Many financial reporting and forecasting will depend upon accuracy of these tables and hence we need to fix
 ASAP to maintain the freshness of the data.
* Point of contact for this data is the FP&A team(Hossein Atlasi & Ravi Prakash)

## Dependencies
This job is not dependent on any other job.

## Links
* Asana Task for this effort: https://app.asana.com/0/1200556039051844/1200894832094169/f
* Data Engineering Slack channel: #data-eng-team
* PRD: https://docs.google.com/document/d/1-do-nRti6kdRewoAjIUgZwKuQndfgmBO4_aCwhLz6c0/edit#


