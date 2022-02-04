{{
    config(
        materialized="view",
        tags=["pipedrive"]
    )
}}

with split_bidding_competitors AS (
  SELECT dh.id
      , dh.CUSTOM_BIDDING_COMPETITOR_SELECT_NONE_INSTEAD_OF_LEAVING_BLANK_
      , split_bidding_competitor.*
      , split_bidding_competitor.value as bidding_competitor
    FROM {{ source('pipedrive', 'deal_history') }} as dh
        , LATERAL SPLIT_TO_TABLE(dh.CUSTOM_BIDDING_COMPETITOR_SELECT_NONE_INSTEAD_OF_LEAVING_BLANK_, ',') AS split_bidding_competitor
    WHERE dh.deleted = false
      AND dh._fivetran_active = true
      AND dh.pipeline_id = 1
      AND LOWER(IFNULL(split_bidding_competitor.value, 'none')) NOT IN ('null', 'none')
)
, cleaned_bidding_competitors AS (
  SELECT id
      , ARRAY_TO_STRING(
          ARRAY_AGG(DISTINCT bidding_competitor) WITHIN GROUP (ORDER BY bidding_competitor ASC)
          , ';'
        ) AS comma_separated_bidding_competitors
  FROM split_bidding_competitors
  GROUP BY id
)
select
    dh.id as deal_id,
    dh.org_id,
    st.name as deal_stage,
    dh.title as deal_title,
    dh.custom_city as deal_city,
    IFNULL(cleaned_bidding_competitors.comma_separated_bidding_competitors, 'None') AS bidding_competitor,
    --Close date is required in Salesforce, so if none in Pipedrive, set one far into the future
    COALESCE(
      CONVERT_TIMEZONE('America/Los_Angeles', dh.close_time)::DATE
      , dh.EXPECTED_CLOSE_DATE
      , '2050-12-31'
    ) AS close_date,
    dh.user_id as owner_id,
    dh.value as deal_value,
    dh.custom_building_status as building_status,
    case
      when typeof(custom_lead_source) = 'OBJECT'
        then custom_lead_source:value::int
      else custom_lead_source::int
    end as lead_source_person_id,
    dh.person_id,
    dh.custom_lead_type as lead_type,
    dh.CUSTOM_BRAND_REVIEW_LINK as brand_review_link,
    dh.CUSTOM_LEASE_COMMENCEMENT_DATE as lease_commencement_date,
    dh.CUSTOM_LINK_TO_UNDERWRITING as link_to_underwriting,
    CASE
      WHEN dh.custom_loi_status = 'LOI Signed' OR st.name = 'Lease Negotiation' THEN 'Yes'
      ELSE 'No'
    END as loi_signed,
    dh.probability,
    CASE
      WHEN dh.custom_renewal_ = 'yes' THEN 'Renewal'
      WHEN CONTAINS(LOWER(dh.title), 'expansion') THEN 'Existing Business'
      WHEN CONTAINS(LOWER(dh.title), 'renegotiation') THEN 'Renegotiation'
      ELSE 'New Business'
    END AS type,
    dh.CUSTOM_LEGACY_LINK_TO_UNDERWRITING_ as legacy_underwriting_link,
    dh.CUSTOM_DEAL_DEAD_BEFORE_GO_LIVE_ as dead_before_go_live,
    dh.CUSTOM_DRIVE_FOLDER_LINK as drive_folder_link,
    dh.CUSTOM_LEAD_SOURCE_LINK as lead_source_link,
    dh.CUSTOM_DEBT_REVIEW_COMPLETE as is_debt_review_complete,
    dh.WON_TIME,
    dh.CUSTOM_UNITS_IN_BUILDING as number_of_units_in_building,
    case
      when typeof(custom_property_manager) = 'OBJECT'
        then custom_property_manager:value::int
      else custom_property_manager::int
    end as property_manager_org_id,
    dh.CUSTOM_CONSTRUCTION_COMPLETION_DATE as construction_completion_date,
    dh.CUSTOM_PROPERTY_TYPE as property_type,
    dh.CUSTOM_BUILDING_WEBSITE as building_website,
    case
      when typeof(CUSTOM_PRIMARY_LENDER) = 'OBJECT'
        then CUSTOM_PRIMARY_LENDER:value::int
      else CUSTOM_PRIMARY_LENDER::int
    end as primary_lender_org_id,
    dh.CUSTOM_ZONING_CODE as zoning_code,
    dh.CUSTOM_DEAL_REGION as deal_region,
    dh.CUSTOM_LATITUDE_DO_NOT_EDIT_ as deal_latitude,
    dh.CUSTOM_LONGITUDE_DO_NOT_EDIT_ as deal_longitude,
    dh.lost_reason,
    dh.lost_time,
    dh.stage_change_time,
    concat(dh.CUSTOM_HOUSE_NUMBER, ' ', CUSTOM_STREET_ROAD_NAME) as street,
    dh.CUSTOM_CITY_TOWN_VILLAGE_LOCALITY,
    dh.CUSTOM_STATE_COUNTY,
    dh.CUSTOM_COUNTRY,
    dh.CUSTOM_ZIP_POSTAL_CODE
from {{source('pipedrive', 'deal_history')}} as dh
LEFT JOIN cleaned_bidding_competitors
  ON dh.id = cleaned_bidding_competitors.id
join {{source('pipedrive', 'stage')}} as st
     on st.id = dh.stage_id
WHERE dh.deleted = false
  AND dh._fivetran_active = true
  AND dh.pipeline_id = 1
  AND st.name != 'Leads'
order by 1
