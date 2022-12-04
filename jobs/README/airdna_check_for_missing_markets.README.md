# Airdna Check for Missing Market Data Files

## Description
We regularly receive data from Airdna. These data files are loaded into S3 and Snowflake 
for downstream process consumption by the `airdna_raw_ingestion` job. 

Airdna periodically drop files in the designated S3 bucket. This job 
runs once per day to check that we have received the previous day's files.
The script checks for all markets by getting the list of markets from Snowflake.

This job checks that the daily file names (if we have any) comply with the naming convention. 
If any file names are incorrect, we need to correct the names according to the naming convention. 
In addition, the precheck also checks that we have received data for all markets ingested.

## Source
TLDR: All Airdna data are placed in sonder-datalake-production bucket, prefixed with one of the following, 
depending on the nature of the data: airdna/working/daily_properties_new, airdna/working/daily_calendars_new, 
airdna/working/monthly_performance,  airdna/working/monthly_historic_bookings, 
and airdna/working/monthly_extended_properties. 

IMPORTANT: As of this writing, we do NOT have a "staging" location for the source files. If this
job runs in the staging environment (e.g. staging airflow) for testing purpose it will still check
the production S3 bucket.

Details of the data can be found in `airdna_raw_ingestion.README.md`.

## Target
This job does not produce any data. However, when it fails it will send an alert to the on-call
person.
  
## Idempotency:
- The job will do a full re-check when re-run
- The job automatically computes the date to check based on the current UTC date, so it isn't currently
  possible to check other dates

## AirDNA contact: 
Tim Parker is our contact at AirDNA. His email is tim.parker@airdna.co
