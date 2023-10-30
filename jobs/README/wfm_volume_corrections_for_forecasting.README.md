# wfm_volume_corrections_for_forecasting_ingestion_job

## Description
This job helps maintain a dataset that the CGS team uses to track forecast volume corrections in Google sheets.
This jobs ingests the data from the gsheet into S3 and then from s3 to Snowflake.

## Source
Gsheet
 * CGS WFM Volume Corrections for Forecasting
   https://docs.google.com/spreadsheets/d/1YQnFxos715Fnfg-5GlCWbfgFSDSHTi2Jy7Au5JCjork/edit#gid=0

 Gsheet is maintained by Drew Mooney (drew.mooney@sonder.com)

## Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"

The google sheet data is stored in the `DWH.GHSEET.WFM_VOLUME_CORRECTIONS_FOR_FORECASTING` table.

## Idempotency
This job can be safely re-run as many times!
Each run will truncate the snowflake table and load the data.

## Job Failure
In event of failure, the job can be safely rerun.   
