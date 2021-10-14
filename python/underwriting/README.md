# Underwriting Data Extraction

The Underwriting models are done in Google sheets. The information in these sheets is valuable
to many parts of Sonder, so we have set up the extraction of relevant data into Snowflake.

There are currently two tabs of the Underwriting sheets that are extracted:
* `Export | Monthly Cash Flows By Floor Plan`, which contains forecasted monthly cash flows
  * See `python/underwriting/underwriting_data_types/monthly_cashflows.py`
* `Export | Master Schema`, which contains overview metrics
  * See `python/underwriting/underwriting_data_types/overview_metrics.py`

## Adding new overview metrics fields
The list of overview metrics to extract from the Underwriting model needs to change over time as
other parts of Sonder want to make use of Underwriting data. Here are the steps for including new
fields:

1. Coordinate the new fields with the Investment Analysis team (they own the Underwriting model)
2. Add the fields to the UW model template (https://docs.google.com/spreadsheets/d/1ohs1atYj83_Po03ARbYDBuzoS67WHRnxC4Znnj9Ajs8/edit#gid=1247315247)
  * Each field should have a field name, and a database column name (for Snowflake)
  * Be sure to understand the Snowflake data type relevant for the field
    (get examples of the data from the IA team, if necessary)
3. Update the `CREATE_OVERVIEW_METRICS_TABLE_SQL` query in `python/underwriting/underwriting_data_types/overview_metrics.py`
   to include the new columns
  * New fields should be added _near_ (but not exactly at) the bottom of the sheet. 
    The last three columns should always be:
      * `extracted_datetime`
      * `last_updated_datetime`
      * `link_to_underwriting`
  * For example (new lines are marked with `+`):
```sql
  CREATE_OVERVIEW_METRICS_TABLE_SQL = """
  CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
  (
    ...
    ffe_refresh_first_occurrence_date DATE,
    ffe_refresh_frequency_in_months FLOAT,
    total_sonder_work_budget FLOAT,
+   project_scope VARCHAR(50),
+   construction_status VARCHAR(32),
+   previous_use VARCHAR(32),
    extracted_datetime DATETIME,
    last_updated_datetime DATETIME,
    link_to_underwriting VARCHAR(2048)
  )
  """
```
4. Add the new columns to the staging database. For example:
```sql
alter table "DWH_STAGE"."IA_FORECASTING"."UNDERWRITING_MODEL_OVERVIEW_METRICS" 
add column project_scope VARCHAR(50);
alter table "DWH_STAGE"."IA_FORECASTING"."UNDERWRITING_MODEL_OVERVIEW_METRICS" 
add column construction_status VARCHAR(32);
alter table "DWH_STAGE"."IA_FORECASTING"."UNDERWRITING_MODEL_OVERVIEW_METRICS" 
add column previous_use VARCHAR(32);
```
5. Update the Overview Metrics configuration file `python/underwriting/underwriting_data_types/overview_metric_configs.yml`. 
   For example (new lines are marked with `+`):
```yaml
  configurations:
    ...
    fields:
      ...
+     - name: Project Scope
+       type: text
+       database_column_name: project_scope
+     - name: Construction Status
+       type: text
+       database_column_name: construction_status
+     - name: Previous Use
+       type: text
+       database_column_name: previous_use
```
6. Test that data are extracted correctly from the sheets and loaded into the new fields
  * To test locally:
    1. Find a deal with an Underwriting sheet that can be used for testing (e.g. contains the necessary fields)
    2. Update the `UNDERWRITING_DEALS_SQL` query to only include that deal. You can temporarily add another
       condition to the WHERE clause: `AND dim_deal.deal_id = 44389`
    3. In your terminal run `sonder login` to retrieve AWS credentials
    4. Configure your terminal to connect to AWS with `staging` account: run `eval $(sonder config aws -a staging)`
    5. Set environment variable for `ally` CLI to find `deng-jobs` job-specs: run `export ALLY_JOBS_DIRECTORY=~/work/data_engineering/deng-jobs/jobs`
    6. Run `ally run task underwriting_load_data_to_snowflake.load_overview_metrics_to_s3_and_snowflake --environment=staging`
    7. Remove the extra condition added to the WHERE clause in `UNDERWRITING_DEALS_SQL`
    8. Verify that the data were properly extracted and loaded into Snowflake
      * If you find the sheet is skipped because Snowflake is already up-to-date, you may need to modify the sheet
        so it appears to have a modification: update an unused empty cell (then clean up), then you can re-run `ally run ...`
7. Assuming the staging ally job correctly loaded data into the staging Snowflake table,
   update the production database table to include the new columns. For example:
```sql
alter table "DWH"."IA_FORECASTING"."UNDERWRITING_MODEL_OVERVIEW_METRICS" 
add column project_scope VARCHAR(50);
alter table "DWH"."IA_FORECASTING"."UNDERWRITING_MODEL_OVERVIEW_METRICS" 
add column construction_status VARCHAR(32);
alter table "DWH"."IA_FORECASTING"."UNDERWRITING_MODEL_OVERVIEW_METRICS" 
add column previous_use VARCHAR(32);
```
