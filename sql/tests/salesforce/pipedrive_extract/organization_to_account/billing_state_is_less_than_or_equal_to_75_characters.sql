SELECT billing_state
FROM {{ ref('organization_to_account') }}
WHERE LENGTH(billing_state) > 75
