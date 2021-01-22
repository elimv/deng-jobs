# netsuite_modeled

## Description
This job loads revenue related transaction for lease inquires from NetSuite. It runs all the sql models present in "sql\root\prod_repl\netsuite_modeled" folder. 

## Source
Database: PROD_REPL
Schemas: NETSUITE_PUBLIC
Table: BILLING_SCHEDULE
       CURRENCIES
       ENTITY
       ITEMS
       MASTER_LEASE
       SYSTEM_NOTES
       TENANT_DETAILS
       TRANSACTION_LINES
       TRANSACTIONS

## Target
Database: PROD_REPL
Schemas: NETSUITE_MODELED
Table: FACT_LEASE_INQUIRIES

## Artifacts
NA

## Idempotency
This job can be safely re-run since this truncates and reloads the table

## SLA times
The job is scheduled to run at minute 5 past every 2nd hour. This table is referred in core data models load so we need to make sure that this rnns successfully before "flatbook_load" starts.

Job failure:
* We need to make sure this job runs successfully atleast once before end of the day to the flatbook_load to pickup right/updated data.

## Dependencies
There is no defined dependcy on this job but "flatbook_load" uses table from this job.

## Links
NA
