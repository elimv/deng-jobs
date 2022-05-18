{{
    config({
    "post_hook": "grant select on {{ this }} to role READONLY_GENERAL",
    "materialized": "table",
    "tags": "anaplan_public"
  })
}}

SELECT
CITY,
GEO,
REGION

FROM {{ref('unit_forecasting_city_mapping')}}