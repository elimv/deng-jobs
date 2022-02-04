SELECT country
FROM {{ ref('person_to_contact') }}
WHERE LENGTH(country) > 75
