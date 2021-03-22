{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}


SELECT 
 'PP' as record_type
,pr.payment_record_number as payment_record_number
,'SO' as brand_code
,'' as REPORT_ID
,'' as SURROGATE_NUMBER 
,'' as PARENT_CHILD_INDICATOR 
,'' as AFFILIATION_OF_TA
,'' as PRIMARY_SOURCE_CODE
,'' as SECONDARY_SOURCE_CODE
,'N' as INVOICE_FLAG
,'Y' as COMMISSION_PROCESSING_FLAG
,'' as GROUPING_ID
,'' as THIRDPARTY_FEE_INVOICE_CODE
,'' as THIRDPARTY_FEE_INVOICE_AMOUNT
,'' as CATEGORY_ID
,to_date('{{ var("run_date") }}','YYYYMMDD') as SNAPSHOT_DATE
FROM {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} pr
WHERE pr.SNAPSHOT_DATE = to_date('{{ var("run_date") }}','YYYYMMDD')