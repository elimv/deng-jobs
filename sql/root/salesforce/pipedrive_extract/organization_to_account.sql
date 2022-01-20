{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}
WITH split_lender_loan_types AS (
  SELECT org.id AS organization_id
      , lender_loan_types.value AS lender_loan_types
  FROM {{source('pipedrive', 'organization')}} as org
    , LATERAL SPLIT_TO_TABLE(custom_lender_loan_types, ',') AS lender_loan_types
)
, cleaned_lender_loan_types AS (
  SELECT organization_id
      , ARRAY_TO_STRING(ARRAY_AGG(DISTINCT split_lender_loan_types.lender_loan_types), ';')
          AS lender_loan_types
  FROM split_lender_loan_types
  GROUP BY organization_id
)
, split_lender_tenants AS (
  SELECT org.id AS organization_id
      , lender_tenants.value AS lender_tenants
  FROM {{source('pipedrive', 'organization')}} as org
    , LATERAL SPLIT_TO_TABLE(custom_lender_tenants, ',') AS lender_tenants
)
, cleaned_lender_tenants AS (
  SELECT organization_id
      , ARRAY_TO_STRING(ARRAY_AGG(DISTINCT split_lender_tenants.lender_tenants), ';')
          AS lender_tenants
  FROM split_lender_tenants
  GROUP BY organization_id
)
select
    org.ID,
    org.ACTIVE_FLAG,
    user.NAME as OWNER_NAME,
    user.EMAIL as OWNER_EMAIL,
    org.owner_id as account_owner_user_id,
    org.Name,
    org.Address as full_address,
    org.ADDRESS_ADMIN_AREA_LEVEL_1,
    org.ADDRESS_ADMIN_AREA_LEVEL_2,
    org.ADDRESS_COUNTRY,
    org.ADDRESS_FORMATTED_ADDRESS,
    org.ADDRESS_LOCALITY,
    org.ADDRESS_POSTAL_CODE,
    CONCAT(org.ADDRESS_STREET_NUMBER, ' ', org.ADDRESS_ROUTE) as ADDRESS_STREET,
    org.ADDRESS_SUBPREMISE,
    org.LABEL,
    org.CUSTOM_RELATIONSHIP_BRIEF as RELATIONSHIP_BRIEF,
    org.CUSTOM_LENDER_TYPE as LENDER_TYPE,
    cleaned_lender_loan_types.lender_loan_types AS lender_loan_types,
    cleaned_lender_tenants.lender_tenants AS lender_tenants,
    org.CUSTOM_ORGANIZATION_TYPE AS ORGANIZATION_TYPE,
    org.CUSTOM_NATIONAL_RELATIONSHIP AS NATIONAL_RELATIONSHIP,
    org.CUSTOM_RELATIONSHIP_STATUS AS RELATIONSHIP_STATUS,
    org.CUSTOM_WEBSITE as WEBSITE,
    org.CUSTOM_GEOGRAPHICAL_REACH as GEOGRAPHICAL_REACH
from {{source('pipedrive', 'organization')}} as org
left join cleaned_lender_loan_types
    on cleaned_lender_loan_types.organization_id = org.ID
left join cleaned_lender_tenants
    on cleaned_lender_tenants.organization_id = org.ID
join {{source('pipedrive', 'user')}} as user
    on org.owner_id = user.ID
where org.ACTIVE_FLAG = true
