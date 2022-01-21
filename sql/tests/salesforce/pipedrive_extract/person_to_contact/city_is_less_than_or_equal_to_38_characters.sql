SELECT city
FROM {{ ref('person_to_contact') }}
WHERE LENGTH(city) > 38
