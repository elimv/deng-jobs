SELECT billing_street
FROM {{ ref('organization_to_account') }}
WHERE LENGTH(billing_street) > 255
