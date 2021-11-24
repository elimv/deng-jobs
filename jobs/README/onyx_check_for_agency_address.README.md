# onyx_check_for_agency_address

## Description
This job runs two tasks:


1. LOAD Static table UTILS.ONYX_AGENCY_ADDRESS using DBT seed to load all the agency address in Onyx 
   feed format. 
2. Compare the agencies (IATA number) in GDS bookings and compare it with the agency in UTILS.ONYX_AGENCY_ADDRESS to 
   make sure all the IATA is present in static table.
    

## Source
Sources for this job are:
1. data/gds_agency_address_for_onyx.csv
2. FLATBOOK_PUBLIC.OTA_RESERVATIONS, CORE_DATA_MODELS.FACT_INQUIRY, CORE_DATA_MODELS.FACT_INQUIRY_ADJUSTMENT
    
## Target
1. UTILS.ONYX_AGENCY_ADDRESS
2. A slack message will be posted in channel #onyx-alert-prod with number of DBT test failures 

## Idempotency
This job can be safely re-run

## SLA times
The job is scheduled to run every Thursday at 16:00 UTC and 28th of every month.
There isn't a matching urgency for the data to be loaded, so job failures can be addressed next business day.

Any dbt test failure needs to be address before 1st of the next month to make sure agency address in 
ONYX.PA_AGENCY_INFORMATION table have addresses in required format and avoid any rejection at Onyx end.

## Dependencies
This job is not dependent on any other job.

## Links
* Data Engineering Slack channel: #data-eng-team
* Onyx Alert Slack channel: #onyx-alert-prod


