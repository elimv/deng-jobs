# underwriting_load_data_to_snowflake

## Description
This job reads Underwriting models from google sheets and loads relevant data into Snowflake.

## Source
Source data comes from google sheets. Each Underwriting model has its own google sheet.
The spreadsheets are read using a service account that is included as a member of the
"Underwriting" shared drive: https://drive.google.com/drive/folders/0AKdB-rX9vYjqUk9PVA.

_Spreadsheet Tabs Read:_ 
* Forecasted monthly cash flows by floor plan are read from the 
`Export | Monthly Cash Flows By Floor Plan` tab
* Overview metrics are read from the `Export | Master Schema` tab

## Target
Data are loaded into Snowflake tables.

Monthly Cashflows:
* (Production) `dwh.ia_forecasting.forecasted_monthly_cashflows_by_floorplan`
* (Staging) `dwh_stage.ia_forecasting.forecasted_monthly_cashflows_by_floorplan`

Overview Metrics:
* (Production) `dwh.ia_forecasting.underwriting_model_overview_metrics`
* (Staging) `dwh_stage.ia_forecasting.underwriting_model_overview_metrics`

## Artifacts
The extracted data are written to CSV format and saved in S3 
* AWS Account: sonder-prod-data (078794231609)
* Role: okta-aws-engineer-read-write

* Bucket: `underwriting-data-production` (production), `underwriting-data-staging` (staging)
* Key: `underwriting_models/results/deal-id_<deal ID>`
* Filenames: 
  * Monthly cash flows: `monthly_cashflows_by_floorplan_<deal ID>_{extraction datetime}.csv`
  * Overview metrics: `overview_metrics_<deal ID>_{extraction datetime}.csv`

Where `<deal ID>` corresponds to the `deal_id` column of the `prod_repl.core_data_model.dim_deal`
table. 

## Idempotency
This job can be safely re-run:

* Google sheets will only be extracted if they have modifications newer than the more recent data
  in Snowflake.
    * Snowflake includes a column of `last_updated_datetime`
    * Newly modified data will be included in the database along with the older versions 

## SLA times
The job is run hourly so changes made by IAs will be promptly reflected in the database. That said,
there isn't a matching urgency for the data to be loaded, so job failures should be addressed next 
business day.

## Dependencies
* Core Data Models (ally job: `ally__core_data_model`)
  * Deal information is read from `dim_deal`
* Google service account
    * GCP project: `Underwriting Data` (ID: underwriting-data-309415)
    * Name: `underwriting-sheet-worker`
    * Email: `underwriting-sheet-worker@underwriting-data-309415.iam.gserviceaccount.com`
    * Unique ID: 108280933721745794286
    * URL: https://console.cloud.google.com/iam-admin/serviceaccounts/details/108280933721745794286
* AWS Secrets Manager:
    * Account: sonder-prod-data (078794231609)
    * Role: okta-aws-engineer-read-write
    * Name: `prod/ally/env`
    * Google service account credentials
        * Secret Name: `UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT`
* Shared drive:
    * Name: `Underwriting`
    * URL: https://drive.google.com/drive/folders/0AKdB-rX9vYjqUk9PVA
* Underwriting model google sheets are created by the Investment Analysts

## Links
* Documentation: https://sonder.help/en/Engineering/data/documentation/underwriting/MonthlyCashflowsToSnowflake
* Investment Analysis Slack channel: #investmentanalysis
