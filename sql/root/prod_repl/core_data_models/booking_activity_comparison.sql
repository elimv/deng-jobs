{{
    config(
        materialized='view',
        schema = "staging"
    )
}}

WITH cdm_rev as
(
SELECT
    date,
    unit_id,
    (str_cancelled + ltr_cancelled + str_cancellation_voucher + ltr_cancellation_voucher) as cdm_cancellation_rev
FROM {{ref('agg_unit_economics_daily')}}
),

ba_rev as
(
SELECT
    date,
    unit_id,
    cancellation_rev as ba_cancellation_rev
FROM {{ref('agg_unit_booking_activity')}}
),

cdm_ba_unit_date_grain as
(
SELECT
    b.date,
    b.unit_id ,
    c.cdm_cancellation_rev ,
    b.ba_cancellation_rev
FROM ba_rev b
FULL OUTER JOIN cdm_rev c USING (date, unit_id)
WHERE 1=1
    and  ( b.ba_cancellation_rev <> 0
        or c.cdm_cancellation_rev <> 0 )
)

SELECT
    date,
    unit_id,
    cdm_cancellation_rev,
    ba_cancellation_rev,
    case when nvl(cdm_cancellation_rev,0) = 0 then 0 else (nvl(cdm_cancellation_rev,0) - nvl(ba_cancellation_rev,0)) * 100 / nvl(cdm_cancellation_rev,0) end cdm_minus_ba_pct_diff,
    case when nvl(ba_cancellation_rev,0) = 0 then 0 else (nvl(ba_cancellation_rev,0) - nvl(cdm_cancellation_rev,0)) * 100 / nvl(ba_cancellation_rev,0) end ba_minus_cdm_pct_diff
FROM cdm_ba_unit_date_grain
ORDER BY 1 desc