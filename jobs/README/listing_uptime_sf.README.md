# listing_uptime_sf

## Description
This job logs the uptime data for channles "TripAdvisor", "Expedia", "Homeaway", "Airbnb", "Bookingcom" in LISTING_UPTIME under DASHBOARDS schema. 

## Source
Data comes from NEWRELIC_ENDPOINT api:
https://insights-api.newrelic.com/v1/accounts/2070358/query

## Target
Data is loaded into the `LISTING_UPTIME` table under DASHBOARDS schema:
"PROD_REPL"."DASHBOARDS"."LISTING_UPTIME"


## Artifacts
Creates table for the schema if it does not exit.

## Idempotency
This job can be safely re-run since it will append the data to the table.


## SLA times
The job is scheduled to run daily. Money team needs to be informed if the job fails.

Job failure:
* Fix within a day or two


## Dependencies
None

## Links
None
