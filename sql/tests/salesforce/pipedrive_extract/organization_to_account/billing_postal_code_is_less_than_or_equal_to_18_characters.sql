SELECT billing_postal_code
FROM {{ ref('organization_to_account') }}
WHERE LENGTH(billing_postal_code) > 18
