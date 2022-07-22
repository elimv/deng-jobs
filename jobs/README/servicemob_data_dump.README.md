# Service Mob data dump

## Description
This job extracts data from snowflake as tab-delimited files and place them on the sftp server backed by 
S3 bucket. 

## Data source
The source of data can be found in the sql statements in the config file under 
python/data_acquisition/service_mob_data_dump/snowflake_to_s3.yaml. 

The job produces 5 files with the following prefix in the file name: stay, property, qa, ssat, 
csat. Each file is uploaded to the from_sonder prefix of the servicemob-data bucket of the 
sonder-prod account. For example, the stay files are uploaded to the from_sonder/stay prefix. 
Data ingestion framework also places the most recently generated data in the latest prefix of 
the same bucket. Service Mob is expected to retrieve the files under the latest prefix
