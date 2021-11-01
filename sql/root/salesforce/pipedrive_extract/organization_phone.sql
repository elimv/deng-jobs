{{
    config(
        materialized="view"
    )
}}

select
    id as organization_id, 
    value as phone_number 
from source('pipedrive', 'organization'), lateral split_to_table(organization.custom_phone_number, ',')
where 
    len(custom_phone_number) > 1 
    and custom_phone_number not like '@'