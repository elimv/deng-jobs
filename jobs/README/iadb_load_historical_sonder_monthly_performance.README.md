# iadb_load_historical_sonder_monthly_performance

## Description
This job computes Sonder performance to be used by the Investment Analysts to underwrite
prospective units to add to Sonder's portfolio. The Job has 4 stages:

1. Compute trailing-twelve month performance (revenue, RevPAR, etc) of Sonder units
   using historical data in the database
2. Aggregate unit data to the building-bed-sleep level   
3. Augment the aggregated building-bed-sleep performance with building features, reviews,
   and third-party data (Walkscore, Trulia)
4. Load results into the IADB

## Source
Data come from several sources:
* Seasonality indices come from the Dragonfly database:
  * `prod_repl.dragonfly_underwriting.seasonality_indices`
* Sonder unit performance data come from the Core Data Models:
  * `prod_repl.core_data_models.agg_unit_economics_monthly_local`
* Sonder unit data and other data:
  * `prod_repl.core_data_models.dim_unit`
  * `prod_repl.core_data_models.dim_date`
* Third-party (Walscore, Trulia) data come from the `thirdparty` database:
  * `thirdparty.trulia.sonder_trulia_neighborhoods_mapping_latest`
  * `thirdparty.walkscore.sonder_properties_walkscores_latest`
* Airbnb reviews and property details come from AirDNA:
  * `dwh.airdna.daily_properties_new_latest`
    
## Target
Data are loaded into the `sonder_forecasting` table of the IADB database:
* `dwh.ia_forecasting.sonder_forecasting`

Investment Analysts typically access a sub-set of the data via the view:
* `dwh.ia_forecasting.sonder_forecasting_latest`

Investment Analysts query the view from the JypyterHub interface:
* https://jupyterhub-iadb.staging.sndr.to/

## Artifacts
Intermediate data files are written to and read from S3
* AWS Account: sonder-master (382627676829)
* Role: okta-aws-engineer-read-write

Trailing twelve month performance of Sonder units (all cities)
* Bucket: underwriting-data (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/sonder_forecasting/sonder-unit-performance.csv

Trailing twelve month performance of Sonder units aggregated by building-bed-sleep (all cities)
* Bucket: underwriting-data (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/sonder_forecasting/sonder-building-bed-sleep-aggregation.csv

Sonder building-bed-sleep data augmented with reviews, property details, third-party data (all cities)
* Bucket: underwriting-data (production), underwriting-data-staging (staging)
* Key: investment_analyst_database/sonder_forecasting/sonder-building-bed-sleep-aggregation-with-additional-features.csv

## Idempotency
This job can be safely re-run:

* New runs will push new files with the same name to S3, however files are versioned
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
This job depends on the `flatbook_load` job, which is responsible for populating
the Core Data Model tables, several of which are used for this IADB Sonder performance job. 
Most importantly:
* `prod_repl.core_data_models.agg_unit_economics_monthly_local`

## Common Issues (and Fixes)
_There are no known common issues_

## Links
* Documentation: https://sonder.help/en/Engineering/data/documentation/iadb
* Investment Analysis Slack channel: #investmentanalysis
