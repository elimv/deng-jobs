# netsuite_v_ben_script

## Description
This job computes the percentage difference between netsuite and ben revenue for a given booked_date, city, channel and item_type sends the result to Money Eng team via Datadog. The job runs netsuite_v_ben_alert.sql (owned by Money Eng) for reconciliation.

## Source
Data come from:
1: flatbook.inquiries
2: flatbook.rental_sites
3: core_data_models.revenue_comparison
4: core_data_models.dim_currency

## Target
The output i.e Netsuite total, ben total and the percentage difference for given booked_date, city, channel and item_type are sent via Datadog to money eng team.

## Artifacts
None

## Idempotency
This job can be safely re-run since the data is not overwritten anywhere.

## SLA times
The job is scheduled to run every 2 hours. 

Job failure:
* Fix within a day or two


## Dependencies
It depends on avaibility of core data model tables(revenue_comparison,dim_currency).


## Links
None