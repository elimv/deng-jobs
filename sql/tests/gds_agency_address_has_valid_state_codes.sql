WITH valid_state_codes AS (SELECT concat(code_value, '-', code_desc_2) AS state_country_code
  FROM prod_repl.utils.onyx_codes
  WHERE code_type = 'STATE'
    AND code_desc_2 IN ('US', 'CA', 'AU')
)

SELECT
  agency_id, concat(agency_state_code, '-', agency_country_code) AS wrong_state_country_codes
FROM {{ ref('gds_agency_address_for_onyx') }}
WHERE agency_country_code IN ('US', 'CA', 'AU')
  AND wrong_state_country_codes NOT IN (
    SELECT state_country_code FROM valid_state_codes
  )
