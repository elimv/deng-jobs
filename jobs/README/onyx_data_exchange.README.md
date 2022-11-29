
# ONYX

Below Asana task contains the document with all Onyx file requirements.

https://app.asana.com/0/1171283401132329/1196891231198617/f
## Description

We partnered with Onyx for Consolidated Commission Payment for all the GDS booking. 
Monthly feed is sent to Onyx in order to send all the bookings related information. 
Only completed and cancelled bookings related information are sent for commission processing purpose.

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

- On Staging: `sonder-datalake-staging (078794231609)`
- On Prod: `sonder-datalake-production (078794231609)`

### SFTP

- On Prod; we upload the files onto Onyx's SFTP
- On Staging; We don't run the job in staging as per specific schedule. 
    Staging job is set to send file to Onyx test location and can be run to send any test file to Onyx.

We also take backup of the files in S3 bucket `sonder-datalake-production`. 
The contents can be validated on S3 Bucket `sonder-deng-sftp-staging (382627676829)` or directly by connecting to the SFTP Server.  

Onyx credentials for sftp can be found under the secret manager `staging/sftp/onyx_*` and `prod/sftp/onyx` on the prod data account 
`078794231609` for staging and production respectively.

Snowflake details used to generate the files can be found in `staging/snowflake/onyx` and `prod/snowflake/onyx` 
for staging and production respectively.

### Airflow execution date and run date parameter

Airflow triggers the DAG at the end of the schedule_interval and "execution" date is always set to the start of the interval there is a 1-month difference. For this reason, this job uses airflow execution date + 1 Month (`next_ds`/`next_ds_dodash`) to run. 
By using `next_ds` as the run date we make sure we are picking up all the records processed in the previous month. 
Same date is also used in dbt model to get all the completed bookings which needs to be sent to Onyx. 
(Helpful article on airflow scheduler: https://towardsdatascience.com/airflow-schedule-interval-101-bbdda31cc463)

## Idempotency
- This job is not idempotent.
- Rerunning the job with the same airflow execution date will replace the files in Onyx's SFTP and in S3
- As part of this job we are taking backup of the file in S3 bucket: sonder-datalake-production folder: /incoming. If we run the job with same date 
    after file was sent then job will fail in push-pr/pm-record step. If we want to resend the files then we need to rename/delete the file 
    from this backup folder.
- Snapshots task checks for the snapshot date and delete exiting records in case it is already present with same day to avoid any duplication.
- Rerunning with same date will not mess up snapshot data.
- Audit table loads are designed to handle upsert condition and it only checks for specific column changes. Rerunning should also not 
  impact this.
- catchup is set to false so that it doesn't create DAG for any missing runs from past. 
- Running with different date after one successful load but file sent failure will cause missing data in the file, since files are 
    getting generated based on snapshot date.

## SLA times

Files will be sent at 10AM EST / 7AM PST / 2PM UTC on 1st of every month.

## Job failure

In event of failure, the job can be rerun for that day. Please re-run the job by clearing the job instead of triggering new DAGs. 
This will make sure it is running with same date. In case of task failure don't rerun the job, clear the failed task because that would only 
rerun the downstream tasks (avoid sending files twice)

One thing we noticed is sometimes Hotelnet sends test booking with blank agency address which leads to failure in GreatExpectations tests. 
In case of GreatExpectations task failure due to only to a test inquiry with a blank address field it appropriate to force send the files. 

In case of any issue with the file, we can inform Veronica Williams (Veronica.Williams@onyxcentersource.com) and Danica Boyd (danica.boyd@sonder.com).
