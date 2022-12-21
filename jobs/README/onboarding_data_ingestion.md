
# Onboarding data ingestion

## Description

We ingest onboarding data periodically into Snowflake database for business partners to analyze. 
We use data ingestion framework to bring external data into S3 and then copy into snowflake 
DWH database.

## Source

At the moment, the onboarding data comes from a web api of the ProCore system and a google
spreadsheet. Procore system requires credentials to connect and they are stored in the 
secrets manager (secret name: prod/ally/env) in the prod-data account. 

## Target

The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"

The google sheet data is stored in the DWH.GSHEET.ONBOARDING_SSOT_TIME table. ProCore data
is stored in the DWH.PROCORE schema. Currently we retrieve project list, project dates and
project details from Procore. 

Note if the code is run on staging cluster, the data is saved in the "stage" version of the
database. 

## Idempotency

The target table contains a ingestion_timestamp column. So each data ingestion run will
generate a different timestamp. No danger of repeated runs. 

## Job failure

In event of failure, the job can be safely rerun. 
