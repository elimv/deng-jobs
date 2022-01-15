SELECT contact.id
  , contact.middle_name
  , contact.last_name
FROM {{ ref('person_to_contact') }} AS contact
WHERE contact.last_name = 'Unknown-Lastname'
    AND contact.middle_name != ''
