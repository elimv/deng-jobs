# Low Velocity Automation

## Description
This job ingests this googlesheet's (https://docs.google.com/spreadsheets/d/1T6ai2MF6o7O6kmTVvVSmOxQTY6CIgUU96kRnXpIXtVA/edit#gid=0) "data" tab
into the dwh.gsheet.low_velocity_automation table. Newly ingested data is appended to the existing data
in the table. The job then runs a dbt script under sql/root/rm_platform/low_velocity_automation to 
materialize the latest ingested data as a view in the rm_platform schema of rm_platform. 

## Failure recovery
One of the most probable reason ingestion could fail is the columns in the sheet have mixed value
types. For example, a column may have mixed floating point number or percentage numbers. 
Make sure to check this google sheet to make sure all values have consistent types in each column. 
  
After making sure all columns have consistent values or fixing any incorrect data types, do the following
1) Delete all the data under the "working" prefix under s3://sonder-datalake-production/gsheet/working/Price_Decreases
2) Clear the failed job on airflow to restart the ingestion.
