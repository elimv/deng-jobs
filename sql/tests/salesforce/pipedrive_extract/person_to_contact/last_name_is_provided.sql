SELECT contact.id
  , contact.last_name
FROM {{ ref('person_to_contact') }} as contact
WHERE LENGTH(TRIM(COALESCE(contact.last_name, ''))) = 0
