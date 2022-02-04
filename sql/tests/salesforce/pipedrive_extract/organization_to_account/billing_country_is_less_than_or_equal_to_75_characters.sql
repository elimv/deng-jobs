SELECT billing_country
FROM {{ ref('organization_to_account') }}
WHERE LENGTH(billing_country) > 75
