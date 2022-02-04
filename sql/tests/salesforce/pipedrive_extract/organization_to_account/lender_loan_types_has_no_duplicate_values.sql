WITH split_lender_loan_types AS (
  SELECT account.account_id_c AS organization_id
      , lender_loan_types.value AS lender_loan_types
  FROM {{ ref('organization_to_account') }} AS account
    , LATERAL SPLIT_TO_TABLE(lender_loan_types_c, ';') AS lender_loan_types
)
SELECT organization_id
  , lender_loan_types
  , COUNT(*) AS number_of_occurences
FROM split_lender_loan_types
GROUP BY organization_id, lender_loan_types
HAVING number_of_occurences > 1
