
# Pipedrive To Salesforce Migration

## Description

This job uses dbt to generate views based on the Pipedrive data that is brought in to Snowflake via Fivetran.
The created views are used to migrate Pipedrive objects into their respective representation in Salesforce.

## Source

The source of the data is the tables in the PIPEDRIVE schema in PROD_REPL.

## Target

The target for this job is the PIPEDRIVE schema in SALESFORCE_MIGRATION_(ENV) db  

## Idempotency

This job can be safely re-run.

## Job failure

In event of failure, the job can be safely rerun. 
