SELECT contact.id
  , contact.email
FROM {{ ref('person_to_contact') }} as contact
WHERE contact.email NOT RLIKE '^[a-zA-Z0-9+_.=/\'-]+@[a-zA-Z0-9.-]+$'
  AND contact.email IS NOT NULL
