{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='snapshot_date'
    )
}}

SELECT DISTINCT 'PA' AS record_type
    , pr.payment_record_number
    , 'SO' AS brand_code
    , pa.agency_name
    , pa.agency_address_1
    , COALESCE(pa.agency_address_2::string,'')AS agency_address_2
    , COALESCE(pa.agency_address_3::string,'') AS agency_address_3
    , COALESCE(pa.agency_city::string,'') AS agency_city
    , COALESCE(pa.agency_state_code::string,'') AS agency_state_code
    , COALESCE(pa.agency_country_code::string,'') AS agency_country_code
    , COALESCE(pa.agency_postal_code::string,'') AS agency_postal_code
    , COALESCE(pa.agency_phone_number::string,'') AS agency_phone_number
    , 'USD' AS agency_payment_currency
    , TO_DATE('{{ var("run_date") }}', 'YYYYMMDD') AS snapshot_date
      FROM
    {{ source('onyx_snapshots', 'pr_payment_record_snapshots')}} AS pr
    LEFT JOIN {{ source('utils', 'gds_agency_address_for_onyx')}} AS pa ON pr.agency_id = LPAD(pa.agency_id,8,0)::string
    WHERE pr.snapshot_date = TO_DATE('{{ var("run_date") }}', 'YYYYMMDD')