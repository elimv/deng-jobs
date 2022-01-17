SELECT contact.id
  , person.name
  , contact.last_name
FROM {{ ref('person_to_contact') }} AS contact
LEFT JOIN {{ source('pipedrive', 'person') }} AS person
  ON person.id = contact.id
WHERE contact.last_name = 'Unknown-Lastname'
    AND LOWER(person.name) NOT REGEXP '^(mrs?\\.? )?[^ ]+,?( [sj]r\\.?)?$'
