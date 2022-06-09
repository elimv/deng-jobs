{{
    config(
        materialized='view'
    )
}}

with max_ingest_date as (
select max(ingest_date) as max_ingest_date, ingestion_timestamp from {{ source("otai_mapping", "otai_mapping")}}
   where ingestion_timestamp = (select max(ingestion_timestamp) from {{ source("otai_mapping", "otai_mapping")}})
  group by ingestion_timestamp
)
select mapping.* from {{ source("otai_mapping", "otai_mapping")}}
as mapping
join max_ingest_date
on max_ingest_date.ingestion_timestamp = mapping.ingestion_timestamp
and max_ingest_date.max_ingest_date = mapping.ingest_date