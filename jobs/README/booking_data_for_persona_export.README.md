# booking_data_for_persona_export

## Description
This job gathers data from multiple sources/schemas which mainly focus on the trust and safety area.
The job will export the data into a csv file and upload it to a S3 bucket. Our external verification provider - Persona will get a notification whenever there is new data available on the S3 bucket.

The purpose of this job is to proactively send related data to Persona, leveraging their new ID verification model and workflow to help Sonder reduce the workload of manual-review during the ID verification process.

## Source
Sources for this job are tables from several sources/schemas.

## Target
Data are loaded into an S3 Bucket:
* `sonder-persona-{env}`
Prefix:
* `sonder-persona/working/booking-data`

## Idempotency
This job can be safely re-run as it will create another file with a UUID

## SLA times
The job is scheduled to run once per day, and the results are not urgently required.

## Dependencies
This job does not have any dependencies.

## Links
* Asana Request: https://app.asana.com/0/1201625337146601/1202980314893130/f
