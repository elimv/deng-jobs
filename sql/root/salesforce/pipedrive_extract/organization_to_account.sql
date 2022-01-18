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
    org.ID as ACCOUNT_ID_C,
    org.ACTIVE_FLAG as ACTIVE_FLAG_C,
   -- user.NAME as OWNER_NAME,
   -- user.EMAIL as OWNER_EMAIL,
    org.owner_id as USER_ID_C,
    org.Name,
   -- org.Address as full_address,
   --left(
    org.ADDRESS_ADMIN_AREA_LEVEL_1
    --, 75)
    as BILLING_STATE,
   -- org.ADDRESS_ADMIN_AREA_LEVEL_2,
   --left(
    org.ADDRESS_COUNTRY
    --, 75)
    as BILLING_COUNTRY,
   -- org.ADDRESS_FORMATTED_ADDRESS,
    --left(
    org.ADDRESS_LOCALITY
    --, 38)
    as BILLING_CITY,
    --left(
    org.ADDRESS_POSTAL_CODE
    --, 18)
    as BILLING_POSTAL_CODE,
    CONCAT(org.ADDRESS_STREET_NUMBER, ' ', org.ADDRESS_ROUTE) as BILLING_STREET,
   -- org.ADDRESS_SUBPREMISE,
   -- org.LABEL,
    org.CUSTOM_RELATIONSHIP_BRIEF as RELATIONSHIP_BRIEF_C,
    org.CUSTOM_LENDER_TYPE as LENDER_TYPE_C,
    replace(org.CUSTOM_LENDER_LOAN_TYPES, ",", ";") as LENDER_LOAN_TYPES_C,
    org.CUSTOM_LENDER_TENANTS AS LENDER_TENANTS_C,
    org.CUSTOM_ORGANIZATION_TYPE AS TYPE,
    org.CUSTOM_NATIONAL_RELATIONSHIP AS NATIONAL_RELATIONSHIP_C,
    org.CUSTOM_RELATIONSHIP_STATUS AS RELATIONSHIP_STATUS_C,
    org.CUSTOM_WEBSITE as WEBSITE,
    org.CUSTOM_GEOGRAPHICAL_REACH as GEOGRAPHICAL_REACH_C
from {{source('pipedrive', 'organization')}} as org
left join cleaned_lender_loan_types
    on cleaned_lender_loan_types.organization_id = org.ID
left join cleaned_lender_tenants
    on cleaned_lender_tenants.organization_id = org.ID
join {{source('pipedrive', 'user')}} as user
    on org.owner_id = user.ID
where org.ACTIVE_FLAG = true
