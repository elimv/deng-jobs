{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}


SELECT DISTINCT 
 'PP' as record_type
,pr.payment_record_number as payment_record_number
,'SO' as brand_code
,NULL as REPORT_ID
,NULL as SURROGATE_NUMBER 
,NULL as PARENT_CHILD_INDICATOR 
,NULL as AFFILIATION_OF_TA
,NULL as PRIMARY_SOURCE_CODE
,NULL as SECONDARY_SOURCE_CODE
,'Y' as INVOICE_FLAG
,'Y' as COMMISSION_PROCESSING_FLAG
,NULL as GROUPING_ID
,NULL as THIRDPARTY_FEE_INVOICE_CODE
,NULL as THIRDPARTY_FEE_INVOICE_AMOUNT
,NULL as CATEGORY_ID
,to_date('{{ var("run_date") }}','YYYYMMDD') as SNAPSHOT_DATE
FROM {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} pr
WHERE pr.SNAPSHOT_DATE = to_date('{{ var("run_date") }}','YYYYMMDD')