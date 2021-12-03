CREATE_PERSON_ADDRESS_LOOKUP_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
(
   person_id NUMBER(38, 0),
   full_address VARCHAR(1024),
   parsed_address OBJECT,
   number VARCHAR(16),
   street VARCHAR(128),
   city VARCHAR(64),
   state VARCHAR(64),
   country VARCHAR(64),
   postal_code VARCHAR(16)
)
"""

PERSONS_IN_NEED_OF_ADDRESS_PARSING_SQL = """
WITH persons_in_need_of_address_parsing AS (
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
        AND full_address IS NOT NULL
        AND address_lookup.person_id IS NULL
)
SELECT person_id
    , full_address
FROM persons_in_need_of_address_parsing
"""

INSERT_ONE_ADDRESS_INTO_LOOKUP_TABLE_SQL = """
INSERT INTO IDENTIFIER(%s)
    (
      person_id
    , full_address
    , parsed_address
    , number
    , street
    , city
    , state
    , country
    , postal_code
    )
    VALUES (
        %(person_id)s
        , %(full_address)s
        , %(parsed_address)s
        , %(number)s
        , %(street)s
        , %(city)s
        , %(state)s
        , %(country)s
        , %(postal_code)s
    )
"""
