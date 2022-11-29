
# medallia

## Description

We partner with Medallia in order to send out surveys to guests after their stay with Sonder.

Sonder sends four files (airbnb, sonder, guest, star_rating) to Medallia daily at 4AM PST and in return recieves a file with the results of the survey from Medillia.

There's a fair bit of interface flexibility as the Medallia team will work with us to define a custom data schema.

## Source

In order to generate the files, we query against `prod_repl`

## Target

Sonder will upload our files onto Medillia's sftp.  See the secret configs for credentials.  Each file has a separate user credential.

## Artifacts

We store a copy of each file we send Medillia in our datalake under `medallia/` suffixed with the airflow run date in their respective bucket below.

### S3 Backups for Auditing

- On Staging: `sonder-datalake-staging (382627676829)`
- On Prod: `sonder-datalake-production (382627676829)`

### SFTP

- On Prod; we upload the files onto Medallia's SFTP
- On Staging; we upload the files into our own S3 Backed SFTP.  The contents can be validated on S3 Bucket `sonder-deng-sftp-staging (382627676829)` or directly by connecting to the SFTP Server.  Credentials can be found under the secret `staging/sftp/medillia_*` on the prod data account `078794231609`

## Idempotency

This job currently hardcodes the date with `current_date` in queries, but however uses the airflow execution date as file formatting.

- This job is not idempotent.
- Rerunning the job with the same airflow execution date will replace the files in Medillia's SFTP and in S3

## SLA times

This must be sent ASAP as it powers prod workflows

The guest file and star rating file currently must be sent at 4AM PST / 12 UTC
The sonder and airbnb file currently must be sent at 3AM PST / 11 UTC

## Job failure

In event of failure, the job can be rerun for that day.


## Contacts

Sonder - Alex Raggazo(alex.ragazzo@sonder.com) 
Medallia - Dheena Allen(dallen@medallia.com)
