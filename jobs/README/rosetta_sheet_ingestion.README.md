# rosetta_gsheet_ingestion_job

## Description
This job ingests the Property, Room_type and Room tabs in the rosetta google sheet
into the  dwh.gsheet.rosetta_property,  dwh.gsheet.rosetta_room_type and  dwh.gsheet.rosetta_room
tables



## Source
Gsheet
 * Rosetta sheet
  https://docs.google.com/spreadsheets/d/1VPqaIAgVjjLgPZvRb6z2Ok7hocgNpDEB7Du43wCqisY/edit?gid=0#gid=0
 Gsheet is maintained by Antonio Docal and Kate Blumberg

## Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive". 

Data is appended to the table(s) after each round of ingestion. 

## Idempotency
This job can be safely re-run as many times!
Each run will truncate the snowflake table and load the data.

## Job Failure
In event of failure, the job can be safely rerun.   
