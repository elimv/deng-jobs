# incident_tracker_ingestion_job

## Description
This job helps maintain a dataset that the Business Resolution team is building daily in Google Sheets.
This jobs ingests the data from the gsheet into S3 and then from s3 to Snowflake.

## Source
Gsheet
 * Incident Tracker
   https://docs.google.com/spreadsheets/d/1greC4e6qc5EU6Ob-ZA-Yceq26gYhApop3X387s7RyqM/edit#gid=1720757679

 Gsheet is maintained by Drew Mooney (drew.mooney@sonder.com)

## Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"

The google sheet data is stored in the `DWH.GHSEET.INCIDENT_TRACKER` table and it powers the [Incident Tracker Metrics](https://10az.online.tableau.com/#/site/sonder/workbooks/2174036/views) report in Tableau.

## Idempotency
This job can be safely re-run as many times!
Each run will truncate the snowflake table and load the data.

## Job Failure
In event of failure, the job can be safely rerun.   
