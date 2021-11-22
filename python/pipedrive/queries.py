CREATE_PERSON_ADDRESS_LOOKUP_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
(
   person_id NUMBER(38, 0),
   full_address VARCHAR(1024),
   parsed_address OBJECT,
   street VARCHAR(128),
   city VARCHAR(64),
   state VARCHAR(64),
   country VARCHAR(64),
   postal_code VARCHAR(16)
)
"""

PERSONS_IN_NEED_OF_ADDRESS_PARSING_SQL = """
SELECT
    id AS person_id
    , custom_full_combined_address AS full_address
    , SPLIT(custom_full_combined_address, ',') AS split_address
    , ARRAY_SIZE(split_address) AS address_elements
    , LTRIM(split_address[address_elements-1]) AS country
  FROM prod_repl.pipedrive.person
  LEFT JOIN IDENTIFIER(%s) AS address_lookup
    ON address_lookup.person_id = person.id
  WHERE LOWER(country) NOT IN ('canada', 'usa')
    AND address_elements = 4
    AND address_lookup.person_id IS NULL
"""
