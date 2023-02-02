
# Onyx Detailed Payment Report Ingestion

## Description

Onyx is the third party which helps Sonder pay commissions to various TMCs/TAs for the GDS bookings. 
The overall process: 
- Sonder sends Onyx files containing data on bookings and commissions payable. 
- Onyx processes the file once a month.
- Onyx then bills Sonder a total amount for all commissions payable
- Onyx then sends commissions to each of the TMC and TAs mentioned in the file
- Onyx creates a Detailed Payment Report with details on each payment made to the TMCs

This job ingests the Detailed Payment Report data into Snowflake.
Below Asana task contains the document with all Onyx file requirements.
https://app.asana.com/0/1171283401132329/1196891231198617/f

### Source

This fetches the detailed payment reports from this SFTP location - `centralftp.onyxcentersource.com` from the folder `outgoing`
 

### Target

The data is loaded into Snowflake table
- On Staging: `prod_repl_stage.onyx.detailed_payment_records`
- On Prod: `prod_repl.onyx.detailed_payment_records`

### Schedule
Onyx generates the report after it processed payments to different TAs and TMCs. Since it does not have a defined schedule this job will be scheduled to run daily to check if there is any DP report to fetch.


### S3 Backups for Auditing
We store a copy of each report we load, in our datalake bucket under the prefix `outgoing`
- On Staging: `sonder-datalake-staging (078794231609)`
- On Prod: `sonder-datalake-production (078794231609)`


### Idempotency

When this job is re-run, it overwrites the file in S3 and inserts the data into Snowflake table.  

- Since it does not delete data before inserting in Snowflake, it is not idempotent
- Rerunning the job with the same airflow execution date will replace the files in S3 but re-insert rows in Snowflake

### SLA times

The ingested data is for internal use only. This is intended to be used for reconciliation by accounting team.
There is no defined SLA as of now. 

### Job failure

In event of failure, the job can be rerun after clearing Snowflake tables using the following query.
`delete from prod_repl.onyx.detailed_payment_records where snapshot_date = <airflow execution date>`

### Contacts

Sonder - Abhinav Aggarwal (abhinav.aggarwal@sonder.com) 
Onyx - Emil Fredrik Kjølner (emil.kjolner@onyxcentersource.com)
