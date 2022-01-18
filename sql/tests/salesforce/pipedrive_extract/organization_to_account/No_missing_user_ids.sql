SELECT
ACCOUNT_ID_C
FROM {{ref('organization_to_account')}}
WHERE
USER_ID_C is null