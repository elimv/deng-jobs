{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}

with name_cleanup as
(
select 
    id, 
    case
        when REGEXP_LIKE(name, '[a-z\']*\.[a-z\']*', 'i')
            then replace(
                initcap(
                    lower(
                        regexp_substr(name, '[a-z\']*\.[a-z\']*', '1', '1', 'i')
                    )
                ), '.', ' '
            )
        when REGEXP_LIKE(name, '[a-z\' \.\-]*', 'i')
            then initcap(lower(name))
        when name like '% (%)'
            then initcap(
                lower(
                    regexp_replace(name, ' \\([a-z\'\/\& ]*\\)', '', '1', '0', 'i')
                )
            )
        when REGEXP_LIKE(name, '[a-z\'\.\-]*\@sonder\.com', 'i')
            then replace(
                initcap(
                    lower(
                        regexp_substr(name, '[a-z\'\.\-]*', '1', '1', 'i')
                    )
                ), '.', ' '
            ) 
        else regexp_substr(name, '[a-z\']* [a-z\']*', '1', '1', 'i')
        end as
    clean_name,
    split(clean_name, ' ') as split_name,
    array_size(split_name) as name_size,
    split_name[0]::string as first_name,
    case 
        when name_size = 2
            then split_name[1]
        else array_to_string(array_slice(split_name, 1, name_size), ' ')
    end::string
    as last_name,    
    name,
    email 
from {{source('pipedrive' ,'user')}} 
where active_flag = true
)
select
    id as user_id,
    first_name,
    last_name,
    email
from name_cleanup
