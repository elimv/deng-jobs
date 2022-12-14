# OTAInsight data ingestion

## Description
This job brings rates, hotels and market insight data from OTAInsight into tables in dwh.otainsight schema. The 
revenue management team is the main user of the data. 

## Data ingestion process
Data is retrieved from the OTAInsight through their API and first saved in the s3://sonder-datalake-production bucket
under the otainsight/working prefix. Currently we ingest hotels, rates and market insight data. 
Once all the data is in the s3 bucket, it is ingested into the corresponding tables in dwh.otainsight schema. 

## Ingestion Cadence
OTAInsight data is ingested multiple times in a week and each ingestion is for a different combination of 
parameters used in the OTAI api call. The cadence and parameters used are: 
* Weekly: 
  1) dba=365, los=1, ota=booking.com
  2) dba=90, los=3, ota=booking.com
* Bi-weekly:
  1) dba=90, los=7,14, ota=booking.com
* Daily:
  1) dba=90, los=1, ota=expedia.com
    2) dba=90, los=1,2,  ota=booking.com


## Failure recovery
The most common failure for the ingestion so far is on the API side. The first of such error is related to
rate limiting on OTAI's server. This will most likely happen when the ingestion job is enabled both on
staging and production airflow. Please double check to make sure that the same jobs are not running on staging airflow.
Once the rate limiting issue is resolved, make sure to delete all the files under the otainsight/working prefix in the 
sonder-datalake-production bucket to avoid duplicate data. After the above steps, please 
restart the job on production again.

Another possible error in the ingestion is due to lack of authorization for some subscription id. You might see
this in the log: 

```
Existing retrieve request had an HTTPError: Received a status code of 403 while status code of 200 is expected
```
This is usually due to a new subscription id that we are not authorized to access yet. This wil usually clear in 2 days. This 
error, however, will block the ingestion from successful completion. In this situation, please contact our account support (see below)
to confirm the root cause of the error and temporarily disable the job and notify in the #rm_data slack channel.

## Account support and contact:
Our account support at OTAInsight is Kristen Labelle: kristen@otainsight.com
