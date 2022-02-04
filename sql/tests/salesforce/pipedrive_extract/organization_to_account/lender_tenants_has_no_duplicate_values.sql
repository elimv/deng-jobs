WITH split_lender_tenants AS (
  SELECT account.account_id_c AS organization_id
      , lender_tenants.value AS lender_tenants
  FROM {{ ref('organization_to_account') }} AS account
    , LATERAL SPLIT_TO_TABLE(lender_tenants_c, ';') AS lender_tenants
)
SELECT organization_id
  , lender_tenants
  , COUNT(*) AS number_of_occurences
FROM split_lender_tenants
GROUP BY organization_id, lender_tenants
HAVING number_of_occurences > 1
