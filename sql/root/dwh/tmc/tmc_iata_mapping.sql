{{
    config(
        materialized='view'
    )
}}

select TAID as IATA
, 'abc' as TMC
, INGEST_DATE as upload_date
from {{ source('tmc_details', 'abc') }}

UNION ALL

select ARC_IATA as IATA
, 'bcd' as TMC
, INGEST_DATE as upload_date
from {{ source('tmc_details', 'bcd') }}

UNION ALL

select IATACODE as IATA
, 'internova' as TMC
, INGEST_DATE as upload_date
from {{ source('tmc_details', 'internova') }}


UNION ALL

select IATA
, 'hickory' as TMC
, INGEST_DATE as upload_date
from {{ source('tmc_details', 'hickory') }}

UNION ALL

select BOOKING_IATA_TIDS  as IATA
, 'flight_centre' as TMC
, INGEST_DATE as upload_date
from {{ source('tmc_details', 'flight_centre') }}

