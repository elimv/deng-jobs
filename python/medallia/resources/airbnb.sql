--Open Questions
    --9 have multiple listing_ids
    -- 112 reviews have no external_reservation_id

--sample file: https://docs.google.com/spreadsheets/d/14GVgxl3boD4sWKoPmjC9B34FNKrlVrbYFOnPjbA8mGU/edit#gid=141404653

with collections as(
  with title_listing as (
    select regexp_replace(NAME, '\\D') as listing_id, 
      content as title_name, 
      NAME 
    from 
      otautomate_public.templates 
    where NAME like '%title%'
  ) 

  select 
    distinct listings.id as listing_id, 
    coalesce(listables.BUILDING_ID, lis.BUILDING_ID) as BUILDING_ID, 
    coalesce(listables.MARKET, lis.MARKET) as MARKET, 
    ac.name as account, 
    max(case when listings.type ilike '%airbnb%' and tl.title_name is not null then tl.title_name 
            when listings.type ilike '%airbnb%' and col.HERO_LISTABLE_ID is not null then lis.ad_name 
            else replace(replace(listings.internal_ref, 'AIRBNB - ', ''),'AIRBNB-', '') 
            end) as Airbnb_title, 
    max(case when listings.type ilike '%airbnb%' then CHANNEL_IDS:listing_id end) as Airbnb_ID 
  FROM 
    otautomate_public.listings 
    left JOIN otautomate_public.collections_listings cl ON cl.listing_id = listings.id 
    left JOIN otautomate_public.collections ON collections.id = cl.collection_id 
    left JOIN otautomate_public.representations r ON r.collection_id = collections.id 
    left JOIN otautomate_public.listables ON listables.id = r.listable_id 
    left join title_listing tl on tl.listing_id = listings.id 
    left join otautomate_public.collections col on col.id = listings.HERO_COLLECTION_ID 
    left join otautomate_public.listables lis ON lis.id = col.HERO_LISTABLE_ID 
    left join otautomate_public.accounts ac on ac.id = listings.ACCOUNT_ID 
  where 
    listings.active = 'TRUE' 
    and collections.active = 'TRUE' 
    and listings._FIVETRAN_DELETED is null 
    and cl._FIVETRAN_DELETED is null 
    and collections._FIVETRAN_DELETED is null 
    and listables._FIVETRAN_DELETED is null 
    and col._FIVETRAN_DELETED is null 
    and lis._FIVETRAN_DELETED is null 
    and r._FIVETRAN_DELETED is null 
    and listings.type ilike '%airbnb%' 
  group by 
    1, 2, 3, 4
), 

inquiries as (
  select *, row_number() over (partition by confirmation_code order by booked_at) rn 
  from flatbook.inquiries i 
  where state = 'booked'
) 


select 
  distinct c.building_id, 
  c.listing_id, 
  c.airbnb_title as primary_collection_name, 
  c.account, 
  c.MARKET, 
  r.submit_date as submitted_at, 
  i.id as inquiry_id, 
  i.confirmation_code as reservation_confirmation_code, 
  i.check_in_dt, 
  i.check_out_dt, 
  case when scores:category ilike '%accuracy%' then SCORES:rating end as accuracy_rating, 
  case when scores:category ilike '%checkin%' then SCORES:rating end as checkin_rating, 
  case when scores:category ilike '%cleanliness%' then SCORES:rating end as cleanliness_rating, 
  case when scores:category ilike '%communication%' then SCORES:rating end as communication_rating, 
  case when scores:category ilike '%location%' then SCORES:rating end as location_rating, 
  case when scores:category ilike '%value%' then SCORES:rating end as value_rating, 
  r.OVERALL_SCORE as overall_rating, 
  r.feedback as private_feedback, 
  r.content as public_review 
from 
  collections c 
  left join otautomate_public.reviews r on r.listing_id = c.listing_id and r.CHANNEL ilike '%airbnb%' 
  left join inquiries i on i.confirmation_code = r.external_reservation_id and i.rn = 1

