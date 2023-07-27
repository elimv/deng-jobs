# saddlecreek_data_ingestion_job

## Description
This job is to ingest the saddlecreek inventory snapshot for each day.
This jobs ingests the data from the sftp server on s3 into Snowflake.

## Source
The file is transmitted by saddlecreek daily over sftp. The sftp location is as below. 
Account: sonder-prod-data (078794231609)
Bucket: sonder-saddlecreek-sftp-production

## Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"

The data stored in the `DWH.SADDLECREEK.SADDLECREEK_INVENTORY_SNAPSHOT`. 


## Job Failure
In event of failure, we need to check the if the file exists in the working folder or the sftp source location.
If yes, the job can be re-run safely.  Job should be run at least once successfully in 24 hours.

## Contacts

- David Cortino (Manager Integration Support) / David.Cortino@SCLOGISTICS.COM
- Mason Kuhl (Associate Integrations Analyst) / Mason.Kuhl@SCLOGISTICS.COM
- Charu Nanda (Data PM)/ Charu.Nanda@SONDER.COM

