# iadb_load_historical_airbnb_monthly_performance

## Description
This job computes Airbnb performance to be used by Investment Analysts to underwrite
prospective units to add to Sonder's portfolio. The job has 3 stages:

1. Compute trailing-twelve month performance (revenue, RevPAR, etc) of Airbnb properties
   using data scraped by AirDNA
2. Augment the performance with property features, reviews,
   and third-party data (Walkscore, Trulia)
3. Load results into the IADB

## Source
Data come from several sources:
* Seasonality indices come from the Dragonfly database:
  * `prod_repl.dragonfly_underwriting.seasonality_indices`
* Airbnb performance data come from AirDNA tables:
  * `dwh.airdna.monthly_performance_new`
* Third-party (Walscore, Trulia) data come from the `thirdparty` database:
  * `thirdparty.trulia.airdna_trulia_neighborhoods_mapping_latest`
  * `thirdparty.walkscore.airdna_properties_walkscores_latest`
* Airbnb reviews and property details come from AirDNA:
  * `dwh.airdna.daily_properties_new`

## Target
Data are loaded into the `airbnb_forecasting` table of the IADB database:
* `dwh.ia_forecasting.airbnb_forecasting`

Investment Analysts typically access a sub-set of the data via the view:
* `dwh.ia_forecasting.airbnb_forecasting_latest`

Investment Analysts query the view from the JypyterHub interface:
* https://jupyterhub-iadb.staging.sndr.to/

## Artifacts
Intermediate data files are written to and read from S3
* AWS Account: sonder-prod-data (078794231609)
* Role: okta-aws-engineer-read-write

Trailing twelve month performance of Airbnb properties, one file per city
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/airbnb_forecasting/job-run_<job-run-timestamp>/<city>-airbnb-performance.csv

Airbnb property data augmented with reviews, property details, third-party data, one file per city
* Bucket: underwriting-data-production (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/airbnb_forecasting/job-run_<job-run-timestamp>/<city>-augmented-airbnb-data.csv

## Idempotency
This job can be safely re-run:

* New runs will create a new folder in S3 for the intermediate data files
* A "manifest" file in S3 will point to the last successful job, so this may be updated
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
This job depends on the `airdna_raw_ingestion` job, which is responsible for populating
the AirDNA tables:
* `dwh.airdna.monthly_performance_new`
* `dwh.airdna.daily_properties_new`

## Common Issues (and Fixes)
_There are no known common issues_

## Links
* Documentation: https://sonder.help/en/Engineering/data/documentation/iadb
* Investment Analysis Slack channel: #investmentanalysis
