# rm_platform_collection_prices

## Description
Collections are listed on distribution platforms (s.com, expedia, booking.com, airbnb, etc). Collections are typically at segment level (a set of similar units in a building roll up to a segment). This collection detail is informational and not used for reporting/ tracking by stakeholders. This job helps to keep record of this collection detail at a date grain, for use by RMP (Revenue Management Platform) stakeholders.
The logic for unit-collection price is the max of the mode unit-prices and set that as the collection price. 

## Source
Collection price is derived using multiple internal source tables (Snowflake):
* flatbook (BEN, CUF)
    * `prod_repl.flatbook.buildings`
    * `prod_repl.flatbook.cities`
    * `prod_repl.flatbook.date_pricing_changes`
    * `prod_repl.flatbook.units`
* Listing, Distribution
    * `prod_repl.otautomate_public.collections`
    * `prod_repl.otautomate_public.collections_listings`
    * `prod_repl.otautomate_public.listables`
    * `prod_repl.otautomate_public.listings`
    * `prod_repl.otautomate_public.representations`
* RMP Tables (derived from flatbook)
    * `rm_platform.rm_platform.unit_occupancy_calendar` 

## Target
Data are loaded into the `COLLECTION_PRICES` table of the RMP database in Snowflake:
* `rm_platform.rm_platform.collection_prices`

## Artifacts
This job uses Python connector to execute following operations on Snowflake
* create /replace staging table
* insert sql output into staging
* delete current date snapshot from final table
* insert from staging table

## Idempotency
This job can be safely re-run !
* In Snowflake, each run does following 
    * create-or-replace staging table
    * insert-into staging table sql output
    * delete-from final table current day snapshot
    * insert-into final from staging
    * truncate staging 
    * job runs ~ < 1 minute 
* There is no risk in as many re-runs !

## SLA times
The job is scheduled to run 4x daily i.e. every 6 hours.  

Job failure:
* Fix within UTC EOD
* At least 1 run per day, for day snapshot
* If job can't be fixed within UTC EOD, query/DML operations need to be manually run in Snowflake to result in the final table


## Dependencies
This job depends on Fivetran enabled sync into Snowflake. For this job, Fivetran syncs Flatbook and OTAutomate Postgres sources into Snowflake. 
* Postgres RDS Connector https://fivetran.com/dashboard/connectors/postgres_rds
    * connector name: `flatbook`
    * connector name: `listing`
* Airflow job `ally__flatbook_load` ensures `prod_repl.flatbook.<views>`  is updated, based on Fivetran synced schema `prod_repl.flatbook_public.<tables>`

Following are the Snowflake schemas, whose freshness drives the output of this job
* `prod_repl.flatbook_public.<tables>`
* `prod_repl.flatbook.<tables>`
* `prod_repl.otautomate_public.<tables>`

## Links
* Fivetran Postgres Connectors: https://fivetran.com/dashboard/connectors/postgres_rds
* Collection Pricing Logic: https://app.asana.com/0/973191112775033/1186798783978225/f
* Pricing Slack channel: #pricing-tech
* Impacted Stakeholder: Dhruv Tyagi [ Revenue ]
