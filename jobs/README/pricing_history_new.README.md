# pricing_history_new

## Description
This job tracks history of price changes for an unit. It runs pricing_backup_new.sql query (owner Money Eng) to generate the result to be added to price_histories_new table. This table feeds into otb_dashboards.sql which is the source of tableau dashboard otb_dashboards used by yeild management.

## Source
Data pulled from flatbook:
Table: prod_repl.flatbook.date_pricing_changes

## Target
Data is loaded into the `price_histories_new` table under DASHBOARDS schema:
"PROD_REPL"."DASHBOARDS"."price_histories_new"


## Artifacts
None

## Idempotency
This job can be safely re-run since the it updates the data of the current snapshot date.


## SLA times
The job is scheduled to run every 11 hours. It needs to run atleast once to get the data for the corresponding snapshot date.

Job failure:
* Fix within a day or two


## Dependencies
None

## Links
None
