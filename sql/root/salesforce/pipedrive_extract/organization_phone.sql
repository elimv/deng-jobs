{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}
-- The intention of everything below to is to extract organization phone data from a single phone field while removing duplication and redundancy with contact phone numbers
with 
clean_person_phone as
(
  select distinct org_id, phone_number from
  (
    select
        O.id as org_id,
        regexp_replace(PP.phone, '[^0-9]', '') as phone_number    
    from {{source('pipedrive', 'person')}} as P
    join {{source('pipedrive', 'person_phone')}} as PP
        on P.id = PP.person_id
    join {{source('pipedrive', 'organization')}} as O
        on P.org_id = O.id
    where 
        PP.phone is not null 
        and PP.phone <> ''
        and len(regexp_replace(PP.phone, '[^0-9]', '')) > 0
    order by 1, 2
   ) as sq
),

person_num_of_nums as
(
  select 
    org_id, 
    count(*) as num_of_nums
  from clean_person_phone
  group by 1
),

clean_org_phone as
(
  SELECT DISTINCT
    org_id,
    phone_number
  FROM (
    select
        id as org_id, 
        regexp_replace(value,  '[^0-9]', '') as phone_number 
    from {{source('pipedrive', 'organization')}}, lateral split_to_table(custom_phone_number, ',')
    where 
        len(custom_phone_number) > 1 
        and custom_phone_number not like '%@%'
    ) as sq
    order by 1, 2
),

org_num_of_nums as 
(
    select
        org_id,
        count(phone_number) as num_of_nums
    from clean_org_phone
    group by 1
),

final_joined as
(
  select
      COP.org_id,
      ONN.num_of_nums as org_num_of_nums,
      ifnull(PNN.num_of_nums, 0) as person_num_of_nums,
      COP.phone_number as org_phone,
      CPP.phone_number as person_phone,
      row_number() over (partition by COP.org_id order by CPP.phone_number) as phone_number_order
  from clean_org_phone as COP
  join org_num_of_nums as ONN
      on ONN.org_id = COP.org_id
  left join clean_person_phone as CPP
    on COP.org_id = CPP.org_id
    and COP.phone_number = CPP.phone_number
  left join person_num_of_nums as PNN
    on PNN.org_id = COP.org_id
  order by cop.org_id, person_phone
)

select 
    FJ.org_id,
    split_numbers.phone_number
from final_joined as FJ
left join (
    select
        id as org_id, 
        value as phone_number
    from {{source('pipedrive', 'organization')}}, lateral split_to_table(custom_phone_number, ',')
    where 
        len(custom_phone_number) > 1 
        and custom_phone_number not like '%@%'
) as split_numbers
    on split_numbers.org_id = FJ.org_id
    and regexp_replace(split_numbers.phone_number, '[^0-9]', '') = FJ.org_phone
where 
      person_phone is null
      or org_num_of_nums = 1
      or phone_number_order = 1
order by 1      
      