--country of origin data
with countries as (
    select distinct account_id
    , last_value(c.name) ignore nulls over (partition by account_id order by created_at) as country
    from flatbook.accounts_phone_numbers
    left join netsuite.countries c on c.short_name = country_name
)

-- used later to derive # of previous bookings & repeat guests, also grabs max_check_out to account for relos
, previous_bookings as (
      with x as (
          select parent_inquiry_id
        , guest_account_id
         , i.inquiry_id
        , i.booked_at
        , i.check_out_dt
        , min(i.booked_at) over (partition by i.table_source,parent_inquiry_id) as min_booked_at
        , max(i.check_out_dt) over (partition by i.table_source,parent_inquiry_id) as max_check_out
        ,i.table_source
        from core_data_models.fact_inquiry i
        left join core_data_models.fact_inquiry_adjustment a on a.inquiry_id = i.inquiry_id and a.table_source = i.table_source
        where i.state_derived = 'booked'
        and guest_account_id is not null
    )
    select distinct parent_inquiry_id
    , min_booked_at
    , max_check_out
    , guest_account_id
    , inquiry_id
    , table_source
    , dense_rank() over (partition by table_source,guest_account_id order by min_booked_at) as booking_order
        --used to dedupe later
    , row_number() over (partition by table_source,parent_inquiry_id order by booked_at desc) as child_inquiry_order
    from x
    where check_out_dt = max_check_out
)

, ts_check as  (
    select id,inquiry_id,result as ts_check_result
    from flatbook.tas_risk_reports
    where COALESCE(_fivetran_deleted,FALSE) = FALSE
    qualify row_number() over (partition by inquiry_id order by updated_at::date desc) = 1
)

, listing_ad_name AS (
  WITH title_listing AS (
    SELECT regexp_replace(NAME, '\\D') AS listing_id, 
      content AS title_name, 
      NAME 
    FROM otautomate_public.templates
    WHERE NAME like '%title%'
  ) 

  SELECT 
    DISTINCT listables.building_id,
    max(CASE WHEN TYPE ilike '%booking%' THEN tl.title_name END) AS building_ad_name 
  FROM 
    otautomate_public.listings 
    LEFT JOIN otautomate_public.collections_listings cl ON cl.listing_id = listings.id 
    LEFT JOIN otautomate_public.collections ON collections.id = cl.collection_id 
    LEFT JOIN otautomate_public.representations r ON r.collection_id = collections.id 
    LEFT JOIN otautomate_public.listables ON listables.id = r.listable_id 
    LEFT JOIN title_listing tl ON tl.listing_id = listings.id 
  WHERE
    listings.active = TRUE
    AND collections.active = TRUE
    AND listables.active = TRUE
    AND COALESCE(listings._fivetran_deleted,FALSE) = FALSE
    AND COALESCE(cl._fivetran_deleted,FALSE) = FALSE
    AND COALESCE(collections._fivetran_deleted,FALSE) = FALSE
    AND COALESCE(listables._fivetran_deleted,FALSE) = FALSE
  GROUP BY 1
)

, flatbook_ad_name as 

(
select  building_id , max(BOOKING_COM_AD_NAME) as building_ad_name from flatbook.units
group by 1 
)

, building_display_name as 
(
select id as building_id, display_name as building_display_name  from flatbook.buildings
)

select i.inquiry_id
    , a.first_name
    , a.last_name
    , a.email
    , i.check_in_dt
    , i.check_out_dt
    , u.building_id
    , coalesce(ba.building_ad_name, fa.building_ad_name, building_display_name.building_display_name) as ad_name
    , inq.confirmation_code
    , i.unit_id
    , u.internal_ref
    , a.phone
    , i.state_derived as reservation_status
    , a.trust_and_safety_state
    , i.rental_site_name as channel
    , c.country as country_of_origin
    , datediff('year', date_of_birth, i.booked_at) as age
    , case when a.marketing_opt_in then true else false end as marketing_opt_in
    , i.inquiry_type
    , case when pb.booking_order > 1 then true else false end as repeat_guest
    , pb.booking_order - 1 as previous_bookings
    , ts_check_result
    , concat('https://admin.sonder.com/inquiries/',i.inquiry_id) as inquiry_link
    , i.table_source
from core_data_models.fact_inquiry i
    left join flatbook.accounts a on a.id = i.guest_account_id
    left join core_data_models.dim_unit u on u.id = i.unit_id
    left join flatbook.inquiries inq on inq.id = i.inquiry_id and i.table_source = 'inquiries'
    left join countries c on c.account_id = a.id
    left join core_data_models.fact_inquiry_adjustment adj on adj.inquiry_id = i.inquiry_id and adj.table_source = i.table_source
    left join previous_bookings pb on pb.inquiry_id = adj.inquiry_id and adj.table_source = pb.table_source
    left join ts_check ts on ts.inquiry_id = i.inquiry_id
    left join listing_ad_name ba ON ba.building_id = u.building_id 
    left join flatbook_ad_name fa on fa.building_id = u.building_id 
    LEFT JOIN building_display_name on building_display_name.building_id = u.building_id 
where i.table_source in ('inquiries')
    and i.check_out_dt = dateadd('day', -1, current_date)
    and i.inquiry_type in ('GuestInquiry')
    and (a.trust_and_safety_state in ('trusted', 'approved')
            or a.trust_and_safety_state is null)
    and a.email not like '%sonder.com%'
    and i.guest_account_id is not null
    and i.rental_site_name <> 'Airbnb'
    and i.state_derived = 'booked'
    and pb.child_inquiry_order = 1

union all

select i.inquiry_id
    , trim(inq.name) as first_name
    , NULL as last_name
    , inq.email
    , i.check_in_dt
    , i.check_out_dt
    , u.building_id
    , coalesce(ba.building_ad_name, fa.building_ad_name, building_display_name.building_display_name) as ad_name
    , NULL AS confirmation_code
    , i.unit_id
    , u.internal_ref
    , inq.phone as phone
    , i.state_derived as reservation_status
    , 'Trusted' AS trust_and_safety_state
    , i.rental_site_name as channel
    , NULL as country_of_origin
    , NULL as age
    , NULL as marketing_opt_in
    , i.inquiry_type
    , NULL as repeat_guest
    , NULL as previous_bookings
    , NULL as ts_check_result
    , concat('https://admin.sonder.com/lease_inquiries/',i.inquiry_id) as inquiry_link
    , i.table_source
from core_data_models.fact_inquiry i
    left join core_data_models.dim_unit u on u.id = i.unit_id
    left join flatbook.flex_leases_tenants inq on inq.lease_inquiry_id = i.inquiry_id 
    left join listing_ad_name ba ON ba.building_id = u.building_id 
    left join flatbook_ad_name fa on fa.building_id = u.building_id 
    left join building_display_name on building_display_name.building_id = u.building_id 
where i.table_source in ('lease_inquiries')
    and i.check_out_dt = dateadd('day', -1, current_date)
    and inq.email <> ''
    and i.rental_site_name <> 'Airbnb'
    and i.state_derived = 'booked'
