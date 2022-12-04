# Salesforce routing building launch dates ingestion

## Description
This job ingests this googlesheet's (https://docs.google.com/spreadsheets/d/1k7z3cM6ZmpLAC9kNP5qoSpxwaIQh12yJfsbeGirasWQ/edit#gid=0) "data" tab
into the dwh.gsheet.routing_building_launch_dates table. New data is appended to the existing data. 
It then runs a dbt script (see the job spec) and materialize the most recently ingested data as a view
in dwh.gsheet.v_routing_building_launch_dates. 

## Failure recovery
One of the most probable reason ingestion could fail is the columns in the sheet have mixed value
types. Make sure to check this google sheet to make sure all values have consistent types in each column. 
  
After making sure all columns have consistent values or fixing any incorrect data types, do the following
1) Delete all the data under the "working" prefix under s3://sonder-datalake-production/gsheet/working/routing_building_launch_dates
2) Clear the failed job on airflow to restart the ingestion.
