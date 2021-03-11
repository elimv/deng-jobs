# smith_travel_research_job

## Description
this job helps maintain a mapping dataset intended to map **markets** in _Smith Travel Research STR_ hotel datasets to **cities** in _Flatbook_   

## Source
Snowflake
 * Smith Travel Research `DWH.SMITH_TRAVEL_RESEARCH.HOTEL_MARKET_DAILY`
 * Flatbook `PROD_REPL.FLATBOOK.CITIES`
  
_ ingestion of the STR dataset is a manual weekly process _ 

## Target
Snowflake
   * `DWH.SMITH_TRAVEL_RESEARCH.STR_MARKET_MAPPING`

## Artifacts
2 tasks in the job
* materialize mapping table `DWH.SMITH_TRAVEL_RESEARCH.STR_MARKET_MAPPING` based on sources STR & Flatbook
* perform data quality check for all STR markets _so if markets are found unmapped, this task would fail_

## Idempotency
This job can be safely re-run as many times!
Each run will materialize tables afresh and check for unmapped entries in the materialized table, hence has no risk with running as many times


## SLA times
The job is scheduled to run 1x weekly i.e. same as upstream STR ingestion  

Job failure:
* Fix within UTC EOD
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table
* **--NOTE--** **If the data quality task fails, it means STR market is unmapped, since a new market is present now than accounted in the sql logic** Fix/remediation should be dealt through a code change to sql transform `<dbt repo>.../dwh/smith_travel_research/str_market_mapping.sql`  


## Dependencies
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on these jobs to have run successfully
* external data ingestion for STR. weekly schedule. Manual ingestion [ contact: Andrew Tatis, Dhruv Tyagi ] 
* internal data Flatbook and CDM [ i.e. Fivetran `flatbook` sync & Airflow job `ally__flatbook_load`]


## Links
* Revenue org Weekly Performance Review WPR dashboards' cities accuracy will be impacted if this job has failures _dashboard owner: Georgia Mangham_

