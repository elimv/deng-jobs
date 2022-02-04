SELECT
  person.id AS person_id
  , contact.id AS contact_id
FROM {{ source('pipedrive', 'person') }} AS person
FULL OUTER JOIN {{ ref('person_to_contact') }} AS contact
  ON person.id = contact.id
WHERE ((person_id IS NULL) OR (contact_id IS NULL))
  AND person.active_flag = TRUE
