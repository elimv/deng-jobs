{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}


SELECT
  'PP' AS record_type
  , pr.payment_record_number AS payment_record_number
  , 'SO' AS brand_code
  , '' AS REPORT_ID
  , '' AS SURROGATE_NUMBER
  , '' AS PARENT_CHILD_INDICATOR
  , '' AS AFFILIATION_OF_TA
  , '' AS PRIMARY_SOURCE_CODE
  , '' AS SECONDARY_SOURCE_CODE
  , 'N' AS INVOICE_FLAG
  , 'Y' AS COMMISSION_PROCESSING_FLAG
  , '' AS GROUPING_ID
  , '' AS THIRDPARTY_FEE_INVOICE_CODE
  , '' AS THIRDPARTY_FEE_INVOICE_AMOUNT
  , '' AS CATEGORY_ID
  , TO_DATE('{{ var("run_date") }}', 'YYYYMMDD') AS SNAPSHOT_DATE
FROM {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr
WHERE pr.SNAPSHOT_DATE = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
