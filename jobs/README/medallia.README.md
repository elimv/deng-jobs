
# medallia

## Description

We partner with Medallia in order to send out surveys to guests after their stay with Sonder.

Sonder sends three files (airbnb, sonder, guest) to Medallia daily at 4AM PST and in return recieves a file with the results of the survey from Medillia.

There's a fair bit of interface flexibility as the Medallia team will work with us to define a custom data schema.

## Source

In order to generate the files, we query against `prod_repl`

## Target

Sonder will offload our files onto Medillia's sftp.  See the secret configs for credentials.  Each file has a separate user credential.

## Artifacts

We store a copy of each file we send Medillia in our datalake under `medallia/` suffixed with the airflow run date.

## Idempotency

This job currently hardcodes the date with `current_date` in queries, but however uses the airflow execution date as file formatting.

- This job is not idempotent.
- Rerunning the job with the same airflow execution date will replace the files in Medillia's SFTP and in S3

## SLA times

This job runs at 4 AM PST every day.  There is no current strict SLA times.

## Job failure

In event of failure, the job can be rerun for that day.
