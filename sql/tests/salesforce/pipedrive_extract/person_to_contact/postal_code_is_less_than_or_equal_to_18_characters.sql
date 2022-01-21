SELECT postal_code
FROM {{ ref('person_to_contact') }}
WHERE LENGTH(postal_code) > 18
