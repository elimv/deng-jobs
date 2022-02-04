SELECT street
FROM {{ ref('person_to_contact') }}
WHERE LENGTH(street) > 255
