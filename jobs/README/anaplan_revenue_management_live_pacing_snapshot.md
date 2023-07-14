# anaplan_ingestion_and_finance_reporting_load

## Description
1. This job copies/snapshots `Live Pacing` version data from `UNIT_FORECASTING_BUILDING_FORECAST`.
2. The data is intended to be used by the Revenue Management team (Lead by: Shruti Challa / Matthew Rohr).
3. The table is incremental (append), and will have a column with a date-stamp that indicates loading date. 
4. SYSADMIN role is used to run the job because we need to maintain restricted access to this schema.
6. Read access is granted to READONLY_GENERAL for this specific table, similar to other Anaplan public tables. That may change in the future.

## Source
Source for data is `PROD_REPL.ANAPLAN.UNIT_FORECASTING_BUILDING_FORECAST`.
    
## Target
Target table is `PROD_REPL.ANAPLAN.ANAPLAN_WEEKLY_PACING_SNAPSHOTS`.

## Idempotency
The job will have a field that contains the date-stamp for the day it was run.
It is scheduled to run every Wednesday at 17 UTC.
In case of failure or any issues, if the job is re-run in the same day (Snowflake system time => AWS_US_EAST_1 / Pacific Time) then the data will be corrected.
Otherwise, incorrect data has to be identified and removed through SQL commands.

## SLA times
The job is scheduled to run once at 1 PM EST i.e 5 PM UTC

Job failure:
* Must notify Revenue Management Team (Matthew Rohr / Owen Fisher).
* Revenue Management is the main consumer of this data.
* In case of issues with source data, contact FP&A team (Primary:Hossein Atlasi, Alternative:Ravi Prakash)

## Dependencies
This job assumes `anaplan_ingestion_and_load_finance_reporting` job has successfully completed the night before.

## Links
* Asana Task for this effort: https://app.asana.com/0/0/1204615190655206/f
* Data Engineering Slack channel: #data-eng-team


