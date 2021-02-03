{{config(materialized="table")}}

SELECT
    'PM'                                                                as record_type,
    'SO'                                                                as brand_code,
    lpad(du.id, 10, 0)                                                  as property_id,
    case when du.life_status = 'dead' then 'D'
         when du.life_status in ('signed') then 'O'
         when du.life_status in ('completed','onboarding') then 'U' end as action_code,
    du.internal_ref                                                     as property_name,
    translate(u.street_number||' '||u.street,
    'ãáàâéèêíóõôçú','aaaaeeeiooocu')                                    as address_line_1,
    du.city                                                             as city_name,
    case when lower(trim(city_name)) = 'london' then 'England'
         when lower(trim(city_name)) = 'montreal' then 'QC'
         when lower(trim(city_name)) = 'ottawa' then 'ON'
         when lower(trim(city_name)) = 'philadelphia' then 'PA'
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
    'reservations@sonder.com'                                           as email_address,
    'W'                                                                 as invoice_delivery_method,
    'Y'                                                                 as direct_debit
FROM {{source('core_data_models', 'dim_unit')}} du
LEFT JOIN {{ source('flatbook', 'units') }} u
    ON du.id = u.id and du.internal_ref = u.internal_ref and du.city_id = u.city_id
WHERE u.bookable_at is not null
