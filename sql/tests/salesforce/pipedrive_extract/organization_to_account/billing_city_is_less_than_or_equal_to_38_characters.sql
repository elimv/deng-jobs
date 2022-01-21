SELECT billing_city
FROM {{ ref('organization_to_account') }}
WHERE LENGTH(billing_city) > 38
