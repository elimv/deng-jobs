# smith_travel_research_census_data_loader

## Description
This job reads Smith Travel Research hotel Census data files, extracts relevant
data, formats it, pushes it as CSV files to S3, and then loads it into Snowflake.

## Source
Source data files are Excel (.xlsx) files provided by STR. These files
need to be loaded manually to S3.

The Excel data files should be uploaded to:
* AWS Account: sonder-prod-data (078794231609)
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/hotel_forecasting/smith_travel_research/census/raw_data/new

## Target
Data are loaded into the Snowflake tables. Each "census_group" is loaded into a separate table:
* Census group: pipeline (hotels under development)
* Table: `dwh.ia_forecasting.smith_travel_research_census_pipeline`


* Census group: existing (existing hotels)
* Table: `dwh.ia_forecasting.smith_travel_research_census_existing`

## Artifacts
Intermediate data files are written to and read from S3
* AWS Account: sonder-prod-data (078794231609)
* Role: okta-aws-engineer-read-write

Raw data files that have already been extracted are moved to a "done" folder:
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/hotel_forecasting/smith_travel_research/census/raw_data/done

Extracted data files:
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/hotel_forecasting/smith_travel_research/census/csv_extract/<census-group>

## Idempotency
This job can be safely re-run:

* Files that have already been extracted will be moved from the "new" folder to the "done" folder in S3
* New (updated) Snowflake tables are created and loaded, and then swapped with the current tables 

## SLA times
The job is run once per month, but new data files are only expected to be loaded sporadically.
When the job fails, it is likely due to new files being loaded. The new data won't be 
available to IAs, so you should coordinate with the IA team to determine the urgency.

Manually inspection of the new data files will likely be required to fix the failure.

## Dependencies
* Manual loading of Smith Travel Research hotel Census data files into S3

## Links
* Documentation: https://sonder.help/en/Engineering/data/documentation/underwriting/SmithTravelResearchCensusData
* Investment Analysis Slack channel: #investmentanalysis
