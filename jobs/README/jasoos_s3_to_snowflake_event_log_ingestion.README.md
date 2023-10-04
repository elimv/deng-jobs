# jasoos_s3_to_snowflake_event_log_ingestion

## Description
This job ingests files from an S3 bucket into Snowflake, without modifying the contents of the S3 bucket.
This job replaces an expensive Snowpipe that used to ingest Jasoos events into Snowflake.
The events are continiously placed into the bucket `jasoos-main-production` on `sonder-prod`.

The job performs the following tasks:
* Looks up the latest S3 object timestamp for each reporter and topic from the Snowflake records
* Scans the source bucket to get the entire directory (prefix) tree
* Constructs the correct prefixes to scan based on the current date or latest snowflake record for that reporter/topic since the events are saved in the following prefix hierarchy: {reporter}/{topic}/{date}/{event}
* Lists all the keys in the prefixes
* Removes keys with timestamp lower than the last timestamp for that reporter/topic
* Download the contents of the keys
* Create a dataframe
* Load to staging table
* Parse the variant columns as JSON
* Insert into target table, removing duplicates that are caused by the fact that the S3 `LastModified` timestamp is only precise to the second and we load 17 records per second

## Source
S3: `jasoos-main-production`
Account: `sonder-prod`

## Target
Snowflake:
Database: `PROD_REPL`
Schema: `JASOOS`
Table: `TXN_EVENTS`

## Idempotency
This job can be safely re-run, assuming all the steps are properly working.

## Job Failure
In event of failure, the job can be safely rerun.   
