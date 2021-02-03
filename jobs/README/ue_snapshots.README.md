# ue_snapshots

## Description
This is to load the snapshot tables related to Unit Economics Dashboards owned by FP&A


## Source
1. Snowflake: Flatbook tables `PROD_REPL.FLATBOOK.<tables>`
2. Snowflake: Tables from DASHBOARD schema `raw_derived_me`,`ue_model_netsuite_inputs_ltr`,`ue_model_netsuite_inputs_partnership`
   * `dashboards.monthly_unit_economics_old` : monthly revenues in USD from the LET
   * `dashboards.rent_schedule_monthly`: monthly rent payment schedule in local currency from the PAM
   * `dashboards.currency_exchange_monthly` : daily currency exchange rates
   * `dashboards.units_derived` : unit information (building, city, live date, dead date etc.) from the CUF
   * `dashboards.unit_economic_transactions` : this is the consolidated output for unit economics transactions

3. Snowflake: UTILS tables
   
   * `utils.temp_ramp_data` : ramp index for months 1-12
   * `utils.temp_seasonality_index` : seasonality index by city and bedroom count
   * `utils.temp_montreal_adj_rent`: hardcoded Montreal units that have discounted rent
   * `utils.temp_seasonality_index_test` : seasonality index by city and bedroom count

## Target
UE Snapshot Tables 
    * `PROD_REPL.DASHBOARDS.DAILY_UNIT_ECONOMICS_SNAPSHOTS` 
    * `PROD_REPL.DASHBOARDS.UE_MODEL_HYBRID_SNAPSHOTS` 
    * `PROD_REPL.DASHBOARDS.UNIT_CALENDARS_SNAPSHOTS`
    * `PROD_REPL.DASHBOARDS.UNIT_ECONOMIC_TRANSACTIONS_SNAPSHOTS`
    * `PROD_REPL.DASHBOARDS.UNIT_ECONOMICS_MODEL_SNAPSHOTS`


## Artifacts
-N/A-

## Idempotency
This job is incremental load and no key is defined in the jobs/models. Since there is no unique key defined for incremental load, we have risk of having duplicate data for particular snapshot date.


## SLA times
The job is scheduled to run 1x daily i.e. 6:00 PM UTC.  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for day snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table


## Dependencies
This job doesn't have any job level dependency. However, from a dataset point of view its dependent on external ingestion (STR, AirDNA `ally__raw_airdna_ingestion` ) and internal Flatbook data ingestion into Snowflake [ i.e. Fivetran `flatbook` sync & Airflow job `ally__flatbook_load`]


## Links
-N/A-
