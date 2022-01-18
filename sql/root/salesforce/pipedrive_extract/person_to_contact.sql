{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}


with base_phone as (
  SELECT 
    * 
  FROM {{source('pipedrive', 'person_phone')}}
  WHERE
    phone not like '%@%.%'
),
work_phone as (
  SELECT 
      PERSON_ID, 
      PHONE, 
      row_number() over (partition by person_id order by phone) as row_num
  FROM base_phone 
  where 
    primary = true AND len(phone) > 0
    AND label != 'mobile'
  qualify row_num = 1
),
mobile_phone as (
  SELECT
    PERSON_ID,
    PHONE,
    row_number() over (partition by person_id order by primary desc) as row_num
  FROM base_phone
  where 
    label = 'mobile' 
    AND len(phone) > 0
  qualify row_num = 1
  order by 1
),
additional_phones as (
  SELECT 
    person_phone.person_id, 
    listagg(person_phone.phone, ', ') within group (order by person_phone.person_id) as phones
  FROM base_phone as person_phone
  LEFT JOIN work_phone
    ON work_phone.person_id = person_phone.person_id
    AND work_phone.phone = person_phone.phone
  LEFT JOIN mobile_phone
    ON mobile_phone.person_id = person_phone.person_id
    AND mobile_phone.phone = person_phone.phone
  WHERE 
    len(person_phone.phone) > 0
    AND work_phone.person_id is null
    AND mobile_phone.person_id is null
  group by person_phone.person_id
),
clean_name as
(
  SELECT
      id,
      name,
      regexp_replace(name, '^mrs?\\.? ', '', 1, 0, 'i') as no_salut,
      regexp_replace(no_salut, ' [sj]r\\.$', '', 1, 0, 'i') as no_salut_suff,
      replace(no_salut_suff, ',', '') as clean_name,
      TRIM(regexp_substr(name, '^mrs?\\.? ', 1, 1, 'i')) as salutation,
      TRIM(regexp_substr(name, ' [sj]r\\.?$', 1, 1, 'i')) as suffix,
      split(clean_name, ' ') as split_name,
      replace(split_name[0], '"', '') as first_name,
      IFF(array_size(split_name) = 1, NULL, split_name[array_size(split_name)-1]) as last_name,
      array_to_string(array_slice(split_name, 1 , array_size(split_name)-1), ' ') as middle_name
  FROM {{source('pipedrive', 'person')}}
  where active_flag = true
),
parsed_address as
(
  SELECT
    id,
    custom_full_combined_address,
    custom_postal_address,
    custom_region,
    custom_location,
    custom_country,
    custom_zip_postal_code,
    custom_city_town_village_locality,
    custom_street_road_name,
    custom_apartment_suite_no,
    custom_district_sublocality,
    custom_house_number,
    split(custom_full_combined_address, ',') as split_address,
    array_size(split_address) as address_elements,
    ltrim(split_address[address_elements-1]) as country,
    ltrim(CASE
        when address_elements = 4 then split_address[0]
        else NULL END)
    as street,
    ltrim(CASE
        when address_elements = 2 then split_address[0]
        when address_elements = 3 then split_address[0]
        when address_elements = 4 then split_address[1]
        else NULL END)
    as city,
    ltrim(CASE
        when address_elements = 3 then split_address[1]
        when address_elements = 4 then split(trim(split_address[2]), ' ')[0]
        else NULL END)
    as state,
    trim(CASE
        when address_elements = 4 then split(trim(split_address[2]), ' ')[1]
        else NULL END)
    as postal_code
  FROM {{source('pipedrive', 'person')}}
  where country in ('Canada', 'USA')
),
address_lookup AS (
SELECT
  person_id
  , CONCAT_WS(' ', address_lookup.building_number, address_lookup.street) AS street
  , address_lookup.city
  , address_lookup.state
  , address_lookup.country
  , address_lookup.postal_code
FROM {{ source('pipedrive_utils', 'person_address_lookup') }} AS address_lookup
QUALIFY ROW_NUMBER() OVER (PARTITION BY person_id ORDER BY created_datetime DESC) = 1
)
SELECT
  P.id,
  owner_id,
  org_id,
  custom_title as title,
  CN.salutation,
  CN.first_name,
  CN.middle_name,
  COALESCE(CN.last_name, 'Unknown-Lastname') AS last_name,
  CN.suffix,
  regexp_replace(regexp_replace(regexp_substr(email, '.+\@.+\..+'), '^[\\s<>\',]*'), '[\\s<>\',]*$') as email,
  IFF(email like 'https://ca.linkedin%', email, NULL) as linked_in_profile,
  P.custom_region as region,
  custom_notes as notes,
  custom_contact_type as contact_type,
  custom_job_title as job_title,
  custom_birthday as birthday,
  IFF(address_lookup.person_id IS NOT NULL, address_lookup.street, parsed_address.street) AS street,
  IFF(address_lookup.person_id IS NOT NULL, address_lookup.city, parsed_address.city) AS city,
  IFF(address_lookup.person_id IS NOT NULL, address_lookup.state, parsed_address.state) AS state,
  IFF(address_lookup.person_id IS NOT NULL, address_lookup.country, parsed_address.country) AS country,
  IFF(address_lookup.person_id IS NOT NULL, address_lookup.postal_code, parsed_address.postal_code) AS postal_code,
  work_phone.phone as work_phone,
  mobile_phone.phone as mobile_phone,
  additional_phones.phones as additional_phones
FROM {{source('pipedrive', 'person')}} as P
JOIN clean_name as CN
  ON P.id = CN.id
LEFT JOIN parsed_address
  ON P.id = parsed_address.id
LEFT JOIN address_lookup
  ON P.id = address_lookup.person_id
LEFT JOIN work_phone
  ON P.id = work_phone.person_id
LEFT JOIN mobile_phone
  ON P.id = mobile_phone.person_id
LEFT JOIN additional_phones
  ON P.id = additional_phones.person_id
