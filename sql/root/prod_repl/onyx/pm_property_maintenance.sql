{{config(materialized="table")}}

SELECT
  'PM' AS record_type
  , 'SO' AS brand_code
  , TO_VARCHAR(du.id) AS property_id
  , CASE WHEN du.life_status IN ('dead') THEN 'D'
    WHEN du.life_status IN ('signed') THEN 'O'
    WHEN du.life_status IN ('complete', 'on_boarding') THEN 'U' END AS action_code
  , du.internal_ref AS property_name
  , TRANSLATE(u.street_number || ' ' || u.street
    , 'ãáàâéèêíóõôçú', 'aaaaeeeiooocu') AS address_line_1
  , '' AS address_line_2
  , du.city AS city_name
  , CASE WHEN LOWER(TRIM(city_name)) = 'boston' THEN 'MA'
    WHEN LOWER(TRIM(city_name)) = 'brussels' THEN 'Brussels'
    WHEN LOWER(TRIM(city_name)) = 'dublin' THEN 'Dublin'
    WHEN LOWER(TRIM(city_name)) = 'edinburgh' THEN 'Scotland'
    WHEN LOWER(TRIM(city_name)) = 'london' THEN 'England'
    WHEN LOWER(TRIM(city_name)) = 'los angeles' THEN 'CA'
    WHEN LOWER(TRIM(city_name)) = 'madrid' THEN 'Madrid'
    WHEN LOWER(TRIM(city_name)) = 'montreal' THEN 'QC'
    WHEN LOWER(TRIM(city_name)) = 'new york city' THEN 'NY'
    WHEN LOWER(TRIM(city_name)) = 'ottawa' THEN 'ON'
    WHEN LOWER(TRIM(city_name)) = 'paris' THEN 'IDF'
    WHEN LOWER(TRIM(city_name)) = 'philadelphia' THEN 'PA'
    WHEN LOWER(TRIM(city_name)) = 'prague' THEN 'Prague'
    WHEN LOWER(TRIM(city_name)) = 'quebec city' THEN 'QC'
    WHEN LOWER(TRIM(city_name)) = 'reykjavik' THEN 'Capital Region'
    WHEN LOWER(TRIM(city_name)) = 'rome' THEN 'Lazio'
    WHEN LOWER(TRIM(city_name)) = 'strasbourg' THEN 'Alsace'
    WHEN LOWER(TRIM(city_name)) = 'tel aviv' THEN 'Tel Aviv District'
    WHEN LOWER(TRIM(city_name)) = 'vancouver' THEN 'BC'
    WHEN LOWER(TRIM(city_name)) = 'washington d.c.' THEN 'DC'
    ELSE u.state_code END AS state_code
  , CASE WHEN LOWER(TRIM(city_name)) = 'london' THEN 'GB'
    WHEN LOWER(TRIM(city_name)) = 'montreal' THEN 'CA'
    WHEN LOWER(TRIM(city_name)) = 'ottawa' THEN 'CA'
    WHEN LOWER(TRIM(city_name)) = 'philadelphia' THEN 'US'
    WHEN LOWER(TRIM(city_name)) = 'washington d.c.' THEN 'US'
    ELSE du.country_code END AS country_code
  , du.postal_code AS postal_code
  , '+1 617 300 0956' AS telephone_number
  , '' AS hotel_tax_id
  , '' AS fax_number
  , '' AS property_funding_currency
  , '' AS property_invoice_currency
  , 'reservations@sonder.com' AS email_address
  , 'W' AS invoice_delivery_method
  , 'N' AS direct_debit
  , '' AS location_id
  , TO_DATE('1999-12-31') AS effective_start_date
  , TO_DATE('1999-12-31') AS effective_termination_date
  , '' AS property_license_number
  , '' AS sub_brand
  , '' AS entity_number
  , '' AS site_sequence_number
  , TO_DATE('1999-12-31') AS exception_start_date
  , TO_DATE('1999-12-31') AS exception_end_date
  , '' AS vat_invoice_flag
  , '' AS funding_flag
FROM {{source('core_data_models', 'dim_unit')}} AS du
LEFT JOIN {{ source('flatbook', 'units') }} AS u
  ON du.id = u.id AND du.internal_ref = u.internal_ref AND du.city_id = u.city_id
WHERE u.bookable_at IS NOT NULL
