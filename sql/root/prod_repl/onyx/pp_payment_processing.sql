{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}


SELECT
  'PP' AS record_type
  , pr_payment_record_snapshots.payment_record_number AS payment_record_number
  , 'SO' AS brand_code
  , '' AS REPORT_ID
  , '' AS SURROGATE_NUMBER
  , '' AS PARENT_CHILD_INDICATOR
  , '' AS AFFILIATION_OF_TA
  --Primary Source Code field is used by Onyx to distinguish between Dhisco and Hotelnet. The logic to find this is by joining with inquiries
  --to find the rental site id, which is used to ascertain the Channel using utils.onyx_codes table.
  , primary_source_mapping.code_value AS PRIMARY_SOURCE_CODE
  , '' AS SECONDARY_SOURCE_CODE
  , 'N' AS INVOICE_FLAG
  , 'Y' AS COMMISSION_PROCESSING_FLAG
  , '' AS GROUPING_ID
  , '' AS THIRDPARTY_FEE_INVOICE_CODE
  , '' AS THIRDPARTY_FEE_INVOICE_AMOUNT
  , '' AS CATEGORY_ID
  , TO_DATE('{{ var("run_date") }}', 'YYYYMMDD') AS SNAPSHOT_DATE
FROM {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr_payment_record_snapshots
JOIN {{ source('flatbook','inquiries' )}} AS inquiries on pr_payment_record_snapshots.payment_record_number = LPAD(inquiries.id, 12, 0)
JOIN {{ source('utils','onyx_codes')}} AS rental_site_mapping on inquiries.rental_site_id::varchar = rental_site_mapping.code_value and rental_site_mapping.code_type = 'CHANNELRENTALSITEMAPPING'
JOIN {{ source('utils','onyx_codes')}} AS primary_source_mapping on rental_site_mapping.code_desc = primary_source_mapping.code_desc and primary_source_mapping.code_type = 'PRIMARYSOURCEMAPPING'
WHERE pr_payment_record_snapshots.SNAPSHOT_DATE = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')
