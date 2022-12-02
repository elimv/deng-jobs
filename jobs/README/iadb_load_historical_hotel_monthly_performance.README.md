# iadb_load_historical_hotel_monthly_performance

## Description
This job computes hotel performance to be used by Investment Analysts to underwrite
prospective units to add to Sonder's portfolio. 

Note, this job uses data provided from Smith Travel Research and Kalibri. These providers
share monthly performance data for hotel _compsets_, that is a group of hotels in the same 
area. This is done to anonymize the data of the individual hotels. All the revenue-related
figures computed by this job are for the compset, and will the same for all hotels in the
compset. Also, if too few hotels in a compset report data in any given month, the entire 
compset may be excluded from the report.

The job has the following stages:

1. Compute trailing-twelve month performance (revenue, RevPAR, etc) for hotel compsets provided
   by Smith Travel Research
2. Compute trailing-twelve month performance (revenue, RevPAR, etc) for hotel compsets provided
   by Kalibri
3. Combine the trailing-twelve month performance data from Smith Travel Research and Kalibri
   and augment the resulting data with property features, and third-party data (Walkscore, Trulia)
4. Load results into the IADB

## Source
Data come from several sources:
* Smith Travel Research hotel performance data (S3):
  * AWS Account: sonder-prod-data (078794231609)
  * Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
  * Base key: `investment_analyst_database/hotel_forecasting/smith_travel_research`
  * Files: `str_hotel_compset_performance.csv`, `str_compset_hotel_listing.xlsx`
* Kalibri hotel performance data (S3):
  * AWS Account: sonder-prod-data (078794231609)
  * Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
  * Base key: `investment_analyst_database/hotel_forecasting/kalibri`
  * Files: `kalibri_hotel_compset_data.xlsx`
* Smith Travel Search hotel Census data:
  * `dwh.ia_forecasting.smith_travel_research_census_existing_latest`
* Third-party (Walscore, Trulia) data come from the `thirdparty` database:
  * `thirdparty.trulia.hotel_trulia_neighborhoods_mapping_latest`
  * `thirdparty.walkscore.hotel_walkscores_latest`
* Booking.com rating data come from the `thirdparty` database:
  * `thirdparty.booking.hotel_reviews_ratings`

## Target
Data are loaded into the `hotel_forecasting` table of the IADB database:
* `dwh.ia_forecasting.hotel_forecasting`

Investment Analysts typically access a sub-set of the data via the view:
* `dwh.ia_forecasting.hotel_forecasting_latest`

Investment Analysts query the view from the JypyterHub interface:
* https://jupyterhub-iadb.staging.sndr.to/

## Artifacts
Intermediate data files are written to and read from S3
* AWS Account: sonder-prod-data (078794231609)
* Role: okta-aws-engineer-read-write

Trailing twelve month performance of Smith Travel Research hotel compsets
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: `investment_analyst_database/hotel_forecasting/smith_travel_research/smith-travel-research-hotel-performance.csv`

Trailing twelve month performance of Kalibri hotel compsets
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: `investment_analyst_database/hotel_forecasting/kalibri/kalibri-hotel-performance.csv`

Hotel data augmented with property details, third-party data
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: `investment_analyst_database/hotel_forecasting/smith_travel_research/smith-travel-research-hotel-performance-with-additional-features.csv`

## Idempotency
This job can be safely re-run:

* New runs will push updated versions of the intermediate data files to S3. File versioning
  is handled by S3.
* The job will overwrite the Snowflake table with a "swap" operation,
  so this will only happen if the table is successfully created
* The view will be re-created, but this is low-risk

## SLA times
The job is scheduled to run once per month, and the results are not urgently required.

Job failure:
* Fix within a day or two

However, if the JupyterHub interface is unable to access the database:
* Fix within a few hours
* Investment Analysts won't be able access data they need for their work
* Coordinate with IA team

## Dependencies
This job depends on the `smith_travel_research_census_data_loader` job, which is responsible for 
populating the Smith Travel Research Census view:
* `dwh.ia_forecasting.smith_travel_research_census_existing_latest`

## Common Issues (and Fixes)
_There are no known common issues_

## Links
* Documentation: https://sonder.help/en/Engineering/data/documentation/iadb
* Investment Analysis Slack channel: #investmentanalysis
