SELECT state
FROM {{ ref('person_to_contact') }}
WHERE LENGTH(state) > 75
