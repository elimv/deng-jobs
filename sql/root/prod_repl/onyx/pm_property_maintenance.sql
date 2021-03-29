{{config(materialized="table")}}

SELECT
    'PM'                                                                as record_type,
    'SO'                                                                as brand_code,
    to_varchar(du.id)                                                   as property_id,
    case when du.life_status in ('dead') then 'D'
         when du.life_status in ('signed') then 'O'
         when du.life_status in ('complete','on_boarding') then 'U' end as action_code,
    du.internal_ref                                                     as property_name,
    translate(u.street_number||' '||u.street,
    'ãáàâéèêíóõôçú','aaaaeeeiooocu')                                    as address_line_1,
    ''                                                                  as address_line_2,
    du.city                                                             as city_name,
    case when lower(trim(city_name)) = 'boston' then 'MA'
         when lower(trim(city_name)) = 'brussels' then 'Brussels'
         when lower(trim(city_name)) = 'dublin' then 'Dublin'
         when lower(trim(city_name)) = 'edinburgh' then 'Scotland'
         when lower(trim(city_name)) = 'london' then 'England'
         when lower(trim(city_name)) = 'los angeles' then 'CA'
         when lower(trim(city_name)) = 'madrid' then 'Madrid'
         when lower(trim(city_name)) = 'montreal' then 'QC'
         when lower(trim(city_name)) = 'new york city' then 'NY'
         when lower(trim(city_name)) = 'ottawa' then 'ON'
         when lower(trim(city_name)) = 'paris' then 'IDF'
         when lower(trim(city_name)) = 'philadelphia' then 'PA'
         when lower(trim(city_name)) = 'prague' then 'Prague'
         when lower(trim(city_name)) = 'quebec city' then 'QC'
         when lower(trim(city_name)) = 'reykjavik' then 'Capital Region'
         when lower(trim(city_name)) = 'rome' then 'Lazio'
         when lower(trim(city_name)) = 'strasbourg' then 'Alsace'
         when lower(trim(city_name)) = 'tel aviv' then 'Tel Aviv District'
         when lower(trim(city_name)) = 'vancouver' then 'BC'
         when lower(trim(city_name)) = 'washington d.c.' then 'DC'
         else u.state_code end                                          as state_code,
    case when lower(trim(city_name)) = 'london' then 'GB'
         when lower(trim(city_name)) = 'montreal' then 'CA'
         when lower(trim(city_name)) = 'ottawa' then 'CA'
         when lower(trim(city_name)) = 'philadelphia' then 'US'
         when lower(trim(city_name)) = 'washington d.c.' then 'US'
         else du.country_code end                                       as country_code,
    du.postal_code                                                      as postal_code,
    '+1 617 300 0956'                                                   as telephone_number,
    ''                                                                  as hotel_tax_id,
    ''                                                                  as fax_number,
    ''                                                                  as property_funding_currency,
    ''                                                                  as property_invoice_currency,
    'reservations@sonder.com'                                           as email_address,
    'W'                                                                 as invoice_delivery_method,
    'N'                                                                 as direct_debit,
    ''                                                                  as location_id,
    to_date('1999-12-31')                                               as effective_start_date,
    to_date('1999-12-31')                                               as effective_termination_date,
    ''                                                                  as property_license_number,
    ''                                                                  as sub_brand,
    ''                                                                  as entity_number,
    ''                                                                  as site_sequence_number,
    to_date('1999-12-31')                                               as exception_start_date,
    to_date('1999-12-31')                                               as exception_end_date,
    ''                                                                  as vat_invoice_flag,
    ''                                                                  as funding_flag
FROM {{source('core_data_models', 'dim_unit')}} du
LEFT JOIN {{ source('flatbook', 'units') }} u
    ON du.id = u.id and du.internal_ref = u.internal_ref and du.city_id = u.city_id
WHERE u.bookable_at is not null
