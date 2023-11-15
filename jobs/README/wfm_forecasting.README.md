# wfm_forecasting_ingestion_job

## Description
This job helps maintain several spreadsheet-based datasets that the CGS team uses to track forecast data.
 * One sheet is used to track manual corrections to historical data for forecasting purposes.
 * Another sheet is used to track monthly forecast outputs in Google sheets.

This jobs ingests the data from the gsheets into S3 and then from s3 to Snowflake.

## Source
Gsheets
 * [CGS WFM Volume Corrections for Forecasting](https://docs.google.com/spreadsheets/d/1YQnFxos715Fnfg-5GlCWbfgFSDSHTi2Jy7Au5JCjork/edit#gid=0)
 * [CGS WFM Forecast Results: Contacts per Occupied Night](https://docs.google.com/spreadsheets/d/1uBKCbpmk2_I6LfbDLKsULy60p_ttTokMlhp2cne_1BU/edit#gid=0)

Gsheets are maintained by Drew Mooney (drew.mooney@sonder.com)

## Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"

The google sheet data is stored in the following tables:
 * `DWH.GHSEET.WFM_VOLUME_CORRECTIONS_FOR_FORECASTING`
 * `DWH.GHSEET.WFM_VOLUME_FORECAST_OUTPUTS`

## Idempotency
This job can be safely re-run as many times!
Each run will truncate the snowflake table and load the data.

## Job Failure
In event of failure, the job can be safely rerun.   
