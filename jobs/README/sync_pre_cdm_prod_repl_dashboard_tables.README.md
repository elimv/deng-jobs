# sync_pre_cdm_prod_repl_dashboard_tables

## Description
This job load the data from flatbook tables into prod_repl.dashboards schema. 
These are pre-cdm models that were being used for reporting before the CDM was built.

## Source
Source of these models is fltabook tables

## Target
The data models are executed daily once and the data is loaded into the prod_repl.dashboards schema.

Below is the list of models currently being loaded.
- units_derived
- inquiries_derived
- unit_economic_transactions_stage
- unit_economic_transactions
- unit_calendars
- daily_unit_economics
- monthly_unit_economics
- occupancy_revenue

List of models decommissioned in March 2023.
PR for decommissioning - https://github.com/Flatbook/deng-jobs/pull/1615

- unit_calendars_old
- daily_unit_economics_old
- monthly_unit_economics_old
- raw_derived_me
- ue_model_hybrid
- unit_economics_model
- otb_dashboard
- raw_lac_data


## Job Failure
In event of failure, the job can be safely rerun.   


## SLA
Units derived and inquiries derived is used in RMP, hence the SLA is 24 hours. It should run successfully once daily. 

