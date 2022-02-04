
WITH all_values AS (
  SELECT DISTINCT
      value AS value_field
  FROM {{ ref('organization_to_account') }}, LATERAL SPLIT_TO_TABLE(lender_loan_types_c, ';')
)
SELECT value_field
FROM all_values
WHERE value_field NOT IN (
 'CMBS'
,'First Mortgage'
,'Mezzanine'
,'Pref. Equity'
)
