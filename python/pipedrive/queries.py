CREATE_PERSON_ADDRESS_LOOKUP_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
(
   person_id NUMBER(38, 0),
   full_address VARCHAR(1024),
   parsed_address OBJECT,
   premise VARCHAR(256),
   building_number VARCHAR(16),
   street VARCHAR(128),
   city VARCHAR(64),
   state VARCHAR(64),
   country VARCHAR(64),
   postal_code VARCHAR(16),
   created_datetime DATETIME
)
"""

PERSONS_IN_NEED_OF_ADDRESS_PARSING_SQL = """
WITH persons_in_need_of_address_parsing AS (
    SELECT
        person.id AS person_id
        , person.custom_full_combined_address AS full_address
        , SPLIT(person.custom_full_combined_address, ',') AS split_address
        , ARRAY_SIZE(split_address) AS address_elements
        , LTRIM(split_address[address_elements-1]) AS derived_country
      FROM PROD_REPL.PIPEDRIVE.PERSON AS person
      LEFT JOIN IDENTIFIER(%s) AS address_lookup
        ON person.id = address_lookup.person_id
      WHERE LOWER(derived_country) NOT IN ('canada', 'usa')
        AND address_elements = 4
        AND address_lookup.person_id IS NULL
        AND active_flag = TRUE
)
SELECT person_id
    , full_address
FROM persons_in_need_of_address_parsing
"""

INSERT_ONE_ADDRESS_INTO_LOOKUP_TABLE_SQL = """
INSERT INTO IDENTIFIER(%(table)s)
    (
      person_id
    , full_address
    , parsed_address
    , premise
    , building_number
    , street
    , city
    , state
    , country
    , postal_code
    , created_datetime
    )
    SELECT
        %(person_id)s
        , %(full_address)s
        , PARSE_JSON(%(parsed_address)s)
        , %(premise)s
        , %(building_number)s
        , %(street)s
        , %(city)s
        , %(state)s
        , %(country)s
        , %(postal_code)s
        , CURRENT_TIMESTAMP()
"""
