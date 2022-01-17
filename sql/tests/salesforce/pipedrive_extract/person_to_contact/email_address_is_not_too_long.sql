-- https://help.salesforce.com/s/articleView?id=000321158&type=1
SELECT contact.id
  , contact.email
FROM {{ ref('person_to_contact') }} as contact
WHERE LENGTH(contact.email) > 256
