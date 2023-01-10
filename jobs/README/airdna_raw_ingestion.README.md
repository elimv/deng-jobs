# Airdna Raw Data Ingestion

## Description
This job ingests Airdna daily and monthly data into S3 and Snowflake for
downstream process consumption. As of this writing we receive from airdna
1. Daily properties and calendar files
2. Monthly performance, bookings and properties files.   

Airdna periodically drop files in the designated S3 bucket. This job 
runs every 6 hours to move the new files (if they exist) from those buckets to sonder-datalake-production
bucket's airdna/working prefix and start ingesting these files. 

## Source
TLDR: When AirDNA delivers the data files, they place them under the Raw_data_stream_dc prefix in the
airdna-data-feed bucket (in Master account). Before file ingestion begins, the job runs the 
move_to_working command to move the files to either sonder-datalake_production or sonder-datalake-staging 
bucket, depending on the environment where this job runs. All Airdna data are prefixed with one of the following, 
depending on the nature of the data: airdna/working/daily_properties_new, airdna/working/daily_calendars_new, 
airdna/working/monthly_performance,  airdna/working/monthly_historic_bookings, 
and airdna/working/monthly_extended_properties. 

IMPORTANT: As of this writing, we do NOT have a "staging" location for the source files. If this
job runs in the staging environment (e.g. staging airflow) for testing purpose, you will want to 
temporarily disable the production job. Otherwise, the production job will also try to grab files
from the above S3 locations, which can either cause your test to be incomplete and/or pollute the
production data. 

Details of the source location, including how the files got there and where they go from there 
can be found [here](#daily-files)

## Target

* Daily calendar data: these files are ingested and transformed into parquet format and stored on S3 in
  airdna/curated/daily_calendars_new/report_date=YYYY-MM-DD. The data is also appended to the 
  table dwh.airdna.daily_calendars_new in snowflake. The latest calendar data is in 
  dwh.airdna.daily_calendars_new_latest table. 
    
* Daily property data: these files are ingested and transformed into parquet format and stored on S3 in 
  airdna/curated/daily_properties_new/report_date=YYYY-MM-DD. The data is also appended to the table
  dwh.airdna.daily_properties_new in snowflake. The latest properties data is in 
  dwh.airdna.daily_properties_new_latest table. 
  
* Monthly performance data: all data is appended to dwh.airdna.monthly_performance_new, and the data with
  the latest reporting month is in dwh.airdna.monthly_performance_new_latest table. 
  
* Monthly extended properties: all data is appended to dwh.airdna.extended_properties, and the data
  with latest reporting month is in dwh.airdna.extended_properties_latest. 
  
* Monthly historic bookings: all data is appended to dwh.airdna.historic_bookings table. 

## Daily files
Every day around 0 hr UTC ( 4pm PDT / 5pm PST) airdna drops the daily
files in bucket s3://airdna-data-feed/ with the Raw_data_stream_dc prefix. This job picks up those 
files and copies them to s3://sonder-datalake-production/airdna/working/daily_properties_new/YYYY-MM-dd and 
s3://sonder-datalake-production/airdna/working/daily_calendars_new/YYYY-MM-dd prefix, where
YYYY-MM-dd represents the UTC date for the files. 

## Daily Calendar files
The daily files should follow a certain naming convention. This is very important as
we rely on the file name to parse the market and date information for the data we receive.
This convention is agreed between sonder and airdna. 
Daily calendar files should be named with the following pattern:
1. Start with the word sonder and followed immediately by an underscore _ 
2. followed by market name, without space and an underscore 
3. followed by the word "forward" and an underscore. 
4. followed by date YYYY-MM-DD, and ".csv"

For example: `sonder_neworleans_forward_2019-11-01.csv`

After the files are copied to the sonder-datalake-production bucket, the ingestion job starts a databricks
job associated with the notebook in Workspace/production_jobs/airdna_job/daily_calendars_import. 
The calendar data import job has an ID of 3143. 

## Daily Property files
The daily property files follow the exact same naming convention as the calendar files, except
the word "forward" is replaced with the word "property". As an example, the calendar files
for atlanta should be named like sonder_atlanta_forward_2021-02-10.csv and property
files should be named like sonder_atlanta_property_2021-02-10.csv

After the files are copied to the target bucket, the ingestion jobs starts a databricks job
associated with the notebook in Workspace/production_jobs/airdna_job/daily_properties_import. 
As of this writing, the property data import job has an ID of 2888. For more details about how
these notebooks work, please visit the documentation
[here](https://docs.google.com/document/d/1QAOQxpAjswq1MRTvLQiKNVSPXUCeDyvs756J2dYcZ3Q/edit#heading=h.h88ythif6qyo).

As of this writing, the property data is ingestion is idempotent, but the calendar data 
is not. This should be fixed in Q2-2021. 


## Monthly files
We currently have 3 types of monthly files. The setup of the ingestion mechanism is 
similar to the daily files, except that these files arrive on a monthly basis. The actual
date when these files arrive are not fixed and files can arrive via multiple day spans. 
Like daily files, the monthly files first arrive in the s3://airdna-data-feed/ with the Raw_data_stream_dc prefix. 
The ingestion job copies them to the working folder in sonder-datalake-production bucket. 

The 3 types of files are monthly_extended_properties, monthly_performance and monthly_historic_booking. 
The first 2 data types also rely on the notebooks on databricks for ingestion. The databricks
jobs for these 2 notebooks are 3171 and 3172. The monthly_historic_booking files are ingested
directly using python code of this job. (python/data_acquisition/airdna/historic_bookings_ingestion.py)

Like the daily jobs, these files should adhere to certain file name conventions for them to be
properly ingested. 

* monthly_extended_properties: Files should start with either state or country name with 
any characters EXCEPT a dash (-), then followed by exactly one dash (-) and followed by the
city or market name with any characters except for underscore (_) , then followed by underscore,
and any string ending in exactly "Property_Extended_Match", then followed by underscore and 
  YYYY-MM-dd date format. An example would be southcarolina-charleston_1Month_Property_Extended_Match_2021-02-12.csv. Note 
  that there is no space between "south" and "carolina". Any character(s) between "south" and "carolina" will be
  fine except a dash (-), which will cause a parsing error. 

* Performance: Files should follow exactly the same format as the extended_properties files except
the string before the dates should end in "Daily_Match". For example, United Kingdom-london_1Month_Monthly_Match_2021-02-12.csv. 
  Notice there is a space between "United" and "Kingdom", which is legal. 
  
All the monthly jobs are idempotent. 
  
## Data quality check:
Current there are 2 data quality checks: 
1. Precheck. Before ingestion begins, the prechck checks that the daily file names (if we have any) 
   comply with the naming convention. If any file names are incorrect, we need to correct the names according
   to the naming convention.
   (In addition, the precheck script is also used to check that we have received data for all markets ingested.
    However, this is done in a separate job. See `airdna_check_for_missing_markets.README.md`.) 
   
2. Great Expectations check. Great Expectations is used to check that a) all the daily files we receive have number 
   of rows within +10% and -10% of the previous 7 days average for each market and b) the price field for 
   the daily calendars data have mostly (>99%) non-null values. 

## Idempotency:
* Daily Calendar data ingestion is _not_ idempotent
* All other ingestion tasks (monthly data, daily property data) are idempotent

## Most common errors: 
* So far the most common errors occur when airdna ships us files with bad naming or garbled columns. This 
happens most often to the monthly files. 
  
## AirDNA contact: 
Tim Parker is our contact at AirDNA. His email is tim.parker@airdna.co
