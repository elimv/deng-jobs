# sync summa

## Description

This job syncs summa events to our datalake.  It takes the difference of bucket contents between the data sink and our data lake and copies over the new files.

This job assumes that files landed in the event data sink are immutable

## Source

- the s3 bucket; `summa-production-events-collection` on the prod account (111664848662)

## Target

- the s3 bucket; `sonder-datalake-production` or `sonder-datalake-staging` depending on the execution environment, both of which are on the Prod-data account (078794231609).

## Idempotency

This job can be safely re-run at any time

## SLA times

- this jobs runs every 15 minutes, there are no strict SLAs at this moment
- on failure; simply rerun as the job is not idempotent but is also not time dependent and requires no templating from airflow

## Dependencies

- a downstream snow pipe consumes the sns notifications and ingests the files into our data warehouse
- if there are issues with the snowpipe setup then its best to requeue the offending files into sns, by copying the files into the datalake bucket manually with aws cli
