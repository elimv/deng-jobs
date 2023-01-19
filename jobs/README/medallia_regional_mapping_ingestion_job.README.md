# medallia_regional_mapping_ingestion_job

## Description
This job helps maintain a dataset that maps all markets to territories and their General Managers and Regional General Managers.
This jobs ingests the data from the gsheet into S3 and then from s3 to Snowflake.

## Source
Gsheet
 * Medallia Region and GM Mapping
   https://docs.google.com/spreadsheets/d/1V2UIuZj9UcpzoCuZZSTk89ZhfVfJYaPUirXoGVz6EdI/edit#gid=1766616260

 Gsheet is maintained by Alex Raggazo(alex.ragazzo@sonder.com)

## Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"

The google sheet data is stored in the `DWH.GHSEET.CITY_REGION_GM_MAPPING`. 
This table is used in sonder.sql script in medallia_sonder job to generate the sonder file that is sent to Medallia daily.


## Idempotency
This job can be safely re-run as many times!
Each run will truncate the snowflake table and load the data.


## Job Failure
In event of failure, the job can be safely rerun.   


