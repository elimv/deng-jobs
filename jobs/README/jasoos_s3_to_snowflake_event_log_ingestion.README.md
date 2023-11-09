# jasoos_s3_to_snowflake_event_log_ingestion

## Description
This job ingests files from an S3 bucket into Snowflake, without modifying the contents of the S3 bucket.
This job replaces an expensive Snowpipe that used to ingest Jasoos events into Snowflake.
The events are continiously placed into the bucket `jasoos-main-production` on `sonder-prod`.

The job performs the following tasks:
* Retrieves the latest S3 object timestamp for each reporter and topic from the Snowflake records
* Scans the source bucket to get the entire directory (prefix) tree
* Prunes the list of prefixes to scan based on the latest snowflake record for that reporter/topic since the events are saved in the following prefix hierarchy: {reporter}/{topic}/{date}/{event}
* Starts 3 async tasks, with queues between them to process the S3 objects:
   1) S3 Key Lister - scans the prefixes, ignoring S3 keys that are old or that landed in the bucket after the job start*, pushing keys to a download queue
   2) S3 Key Downloader - downloads keys from the download queue and pushes them to snowflake queue
   3) Snowflake Loader - batches downloaded files into lots of 100k and loads them to the staging table
* Once all the keys have been downloaded, the staging table gets parsed and merged into the target table

Notes: 
1) Since the `LastModified` property of an S3 object is only accurate to the second, the job always picks up the last set of previously loaded files for a given prefix since that timestamp can contain new files. The duplicates are removed upon merging to the target tables
2) A `ignore_data_before_date` parameter in the format of `YYYY-MM-DD` can be passed to the job to ignore prefixes lower than this date value and is usefull for running in `dev`/`staging` where there are large gaps of data that will result in long run times
3) *Airflow passes the parameter `data_interval_end` to the job to ensure that, as the paginator is listing the contents of the S3 bucket (which is done by filename), files that are arriving into the bucket as it is being listed are ignored since this can cause files to be missed.



## Source
S3: `jasoos-main-production`
Account: `sonder-prod`

## Target
Snowflake:
Database: `PROD_REPL`(_DEV, _STAGING)

Schema: `JASOOS`

Table: `TXN_EVENTS`


## Idempotency
This job can be safely re-run, assuming all the steps are properly working.

## Job Failure
In event of failure, the job can be safely rerun.   
