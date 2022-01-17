{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}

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
    org.CUSTOM_LENDER_LOAN_TYPES as LENDER_LOAN_TYPES,
    org.CUSTOM_LENDER_TENANTS AS LENDER_TENANTS,
    org.CUSTOM_ORGANIZATION_TYPE AS ORGANIZATION_TYPE,
    org.CUSTOM_NATIONAL_RELATIONSHIP AS NATIONAL_RELATIONSHIP,
    org.CUSTOM_RELATIONSHIP_STATUS AS RELATIONSHIP_STATUS,
    org.CUSTOM_WEBSITE as WEBSITE,
    org.CUSTOM_GEOGRAPHICAL_REACH as GEOGRAPHICAL_REACH
from {{source('pipedrive', 'organization')}} as org
join {{source('pipedrive', 'user')}} as user
    on org.owner_id = user.ID
where org.ACTIVE_FLAG = true
