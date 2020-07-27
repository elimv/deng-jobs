{{
    config(
        materialized='incremental',
        unique_key='payment_structure_id',
        schema = "staging"
    )
}}

WITH 
  rents AS (
    SELECT DISTINCT
     ps.id as payment_structure_id
    , ps.contract_id
    , ps.start_date as payment_start_date
    , ps.end_date as payment_end_date
    , to_date(ps.end_date) - to_date(ps.start_date) as payment_period 
    , ps.monthly_amount
    , row_number() OVER (PARTITION BY ps.contract_id ORDER BY ps.start_date desc) as payment_structure_order --This represents the year of the rent contract (lease), in opposite order (so the last year = 1) since different monthly amounts are usually paid each year
    , ps.updated_at
    FROM {{source('flatbook','payment_structures')}} ps 
    )

  SELECT DISTINCT
    r.*
    ,u.id as unit_id
    , CASE 
       WHEN r.payment_structure_order <> 1 AND r.monthly_amount = 0 THEN TRUE
       ELSE FALSE END AS is_abatement
  FROM rents r
  JOIN {{ref('dim_unit')}} u on r.contract_id = u.contract_id

{% if is_incremental() %}
WHERE
r.updated_at::timestamp_ntz > (select max(t.updated_at::timestamp_ntz) from {{ this }} t) 
{% endif %}