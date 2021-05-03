
# ONYX

Below Asana task contains the document with all Onyx file requirements.

https://app.asana.com/0/1171283401132329/1196891231198617/f
## Description

We partnered with Onyx for Consolidated Commission Payment for all the GDS booking. Monthly feed is sent to Onyx in order to send all the bookings related information. Only completed and cancelled bookings related information are sent for commission processing purpose.

Sonder sends two files to Onyx:
- Commission Transaction Processing: This contains, batch header, batch trailer, Payment Record (PR), Payment Record Agency
 	Information (PA) and Payment Record Processing Information (PP). 

- Property Profile Processing: This contains, only Property Maintenance (PM) information which is Unit (Dimensional) information. 


## Source

In order to generate the files, we query against `prod_repl` booking/inquiry tables.

We first store data in PROD_REPL.ONYX and PROD_REPL.ONYX_SNAPSHOT schema and files then generated from the tables in these schema.
Delimiters, batch header and batch trailer are added to the files as part of this job. 


## Target

Targets for this job are tables in PROD_REPL.ONYX and PROD_REPL.ONYX_SNAPSHOT schema and files sent to Onyx.

Sonder uploads files to Onyx's sftp. See the secret configs for credentials.

## Artifacts

We store a copy of each file we send Onyx in our datalake under `onyx/` suffixed with the airflow run date in their respective bucket below.

### S3 Backups for Auditing

- On Staging: `sonder-datalake-staging (382627676829)`
- On Prod: `sonder-datalake-prod (382627676829)`

### SFTP

- On Prod; we upload the files onto Onyx's SFTP
- On Staging; we upload the files into our own S3 Backed SFTP.  The contents can be validated on S3 Bucket `sonder-deng-sftp-staging (382627676829)` or directly by connecting to the SFTP Server.  Credentials can be found under the secret `staging/sftp/onyx_*` on the prod data account `078794231609`

## Idempotency

This job currently uses airflow execution date to run. Same date is used in dbt model to get all the completed bookings which needs to be sent to Onyx. 

- This job is not idempotent.
- Rerunning the job with the same airflow execution date will replace the files in Onyx's SFTP and in S3
- Snapshots task checks for the snapshot date and delete exiting records in case it is already present with same day to avoid any duplication.
- Rerunning with same date will not mess up snapshot data.
- Audit table loads are designed to handle upsert condition and it only checks for specific column changes. Rerunning should also not impact this.

## SLA times

Files will be sent at 10AM EST / 7AM PST / 2PM UTC on 1st of every month.

## Job failure

In event of failure, the job can be rerun for that day. Please re-run the job by clearing the job instead of triggering new DAGs. This will make sure it is running with same date. In case of task failure don't rerun the job, clear the failed task because that would only rerun the downstream tasks (avoid sending files twice)
