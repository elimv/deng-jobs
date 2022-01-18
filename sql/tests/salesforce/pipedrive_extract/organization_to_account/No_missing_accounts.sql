SELECT
o.id
, o.name
, o.created_at
FROM {{ref('organization_to_account')}} o
LEFT JOIN salesforce_re.account a on a.account_id_c::text = o.ACCOUNT_ID_C
WHERE a.account_id_c is null
