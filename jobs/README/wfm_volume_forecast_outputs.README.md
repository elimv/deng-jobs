# wfm_volume_forecast_outputs_ingestion_job

## Description
This job helps maintain a dataset that the CGS team uses to track monthly forecast outputs in Google sheets.
This jobs ingests the data from the gsheet into S3 and then from s3 to Snowflake.

## Source
Gsheet
 * CGS WFM Forecast Results: Contacts per Occupied Night
   https://docs.google.com/spreadsheets/d/1uBKCbpmk2_I6LfbDLKsULy60p_ttTokMlhp2cne_1BU/edit#gid=0

 Gsheet is maintained by Drew Mooney (drew.mooney@sonder.com)

## Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"

The google sheet data is stored in the `DWH.GHSEET.WFM_VOLUME_FORECAST_OUTPUTS` table.

## Idempotency
This job can be safely re-run as many times!
Each run will truncate the snowflake table and load the data.

## Job Failure
In event of failure, the job can be safely rerun.   
