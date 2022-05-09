with countries as (
    select distinct account_id
    , last_value(c.name) ignore nulls over (partition by account_id order by created_at) as country
    from flatbook.accounts_phone_numbers
    left join netsuite.countries c on c.short_name = country_name
)

, ts_check as  (
    select id,inquiry_id,result as ts_check_result
    from flatbook.tas_risk_reports
    where _fivetran_deleted = FALSE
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
    listings.active = 'TRUE' 
    AND collections.active = 'TRUE' 
    AND listables.active = 'TRUE'
    AND listings._FIVETRAN_DELETED is null 
    AND cl._FIVETRAN_DELETED is null 
    AND collections._FIVETRAN_DELETED is null 
    AND listables._FIVETRAN_DELETED is null 
  GROUP BY 1
)

, flatbook_ad_name as 
(
select  building_id , max(BOOKING_COM_AD_NAME) as building_ad_name from flatbook.units
group by 1 
)

SELECT
  r.inquiry_id
  , a.first_name
  , a.last_name
  , a.email
  , i.check_in_dt
  , i.check_out_dt
  , r.building_id
  , coalesce(ba.building_ad_name, fa.building_ad_name) as ad_name
  , inq.confirmation_code
  , i.unit_id
  , u.internal_ref
  , a.phone
  , i.state_derived as reservation_status
  , i.rental_site_name as channel
  , c.country as country_of_origin
  , datediff('year', date_of_birth, i.booked_at) as age
  , case when a.marketing_opt_in then true else false end as marketing_opt_in
  , i.inquiry_type
  , r.creation_date
  , r.feedback_date
  , r.survey_method
  , r.review_channel
  , r.overall_score
  , r.source
  , r.trust_and_safety_state
  , ts_check_result
FROM "CORE_DATA_MODELS_DEV"."GUEST_EXPERIENCE"."FACT_REVIEW"  r
INNER JOIN core_data_models.fact_inquiry i ON r.inquiry_id = i.inquiry_id
INNER JOIN flatbook.accounts a on a.id = i.guest_account_id
INNER join core_data_models.dim_unit u on u.id = i.unit_id
INNER join flatbook.inquiries inq on inq.id = i.inquiry_id and i.table_source = 'inquiries'
left join ts_check ts on ts.inquiry_id = i.inquiry_id
left join listing_ad_name ba ON ba.building_id = u.building_id 
left join flatbook_ad_name fa on fa.building_id = u.building_id 
left join countries c on c.account_id = a.id
where  r.is_csat_survey
    and i.check_out_dt > '6/30/2021'
    and r.feedback_date = dateadd('day', -1, current_date)
    and i.table_source in ('inquiries')
    and i.inquiry_type in ('GuestInquiry')
    and (a.trust_and_safety_state in ('trusted', 'approved')
            or a.trust_and_safety_state is null)
    and i.guest_account_id is not null
    and a.email not like '%sonder.com%'
    and i.state_derived = 'booked'