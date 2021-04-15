CREATE OR REPLACE VIEW PROD_REPL.DRAGONFLY_PIPEDRIVE.DEALS_VIEW copy grants as
SELECT DISTINCT city.name AS city
  , deals."61D893C6D27A30C7AA782433586463F012AC052F"::date AS construction_completion_date
  , deals."3F391BBA936BDFD67B09C807644A9F786AB102BA" AS property_manager
  , deals."4B10A44F3CC325AAA4858F718635751DD86CA151"::date AS lease_commencement_date
  , deals."755A050FBB7D21251CAFBF7301028C6A6C3A5D1B" AS primary_lender
  , deals."9517A9622F55199417B40FEF24B73006DCC8381F" AS num_units_in_building
  , deals."9C7C9C2A8252F0A0AF9676B047739A67ACFE2402" AS building_status
  , deals.add_time
  , deals."BF6AC0129ED2208704BE8C15ECC9CB1D313A4710" AS building_address
  , deals."C35C20CF98DAD99F6BCE6F948F4CA1942BDAEB63" AS lead_type_id
  , lead_type.value AS lead_type
  , deals.close_time
  , deals.creator_user_id
  , deals."D91CBA6379DA29BFD3BF24751A3F4CEECBBA978A" AS link_to_underwriting
  , persons.name AS lead_source_name
  , persons."D6621032A22DD5D230213F4B7015949549DC2D50" AS lead_source_contact_type_id
  , deals.expected_close_date
  , deals.id
  , deals.lost_reason
  , deals.lost_time
  , deals.org_id
  , deals.org_name
  , deals.owner_name
  , deals.person_id
  , deals.person_name
  , deals.stage_change_time
  , deals.stage_id
  , CASE WHEN deals.add_time < '2021-04-09'
      THEN old_stages.name
    ELSE new_stages.name END AS stage
  , CASE WHEN deals.add_time < '2021-04-09'
      THEN old_stages.order_nr
    ELSE new_stages.order_nr END AS stage_order
  , deals.status
  , deals.title
  , deals.update_time
  , deals.user_id
  , deals.value AS num_units
  , deals.won_time
  , deals."10109D65CC98655B8390B71932DDECAFD67620AE" AS bidding_competitor_id
  , deals."0855EF15D77BC3A61EA0CE3F51FCCC9C6092FBE5" AS is_in_core
  , deals."C46F6C80DD6A81DF86765F94073D0CB55F2FACFC" AS property_type_id
  , property_type.value AS property_type
  , CASE
            WHEN deals."3EED8C18BD51B3D8227F7F4B4585054FA94465CC" = ''::text THEN NULL::character varying::text
            ELSE deals."3EED8C18BD51B3D8227F7F4B4585054FA94465CC"
        END AS latitude
  , CASE
            WHEN deals."BE60F938694BD15D2BBF47A8342D69A83082C29B" = ''::text THEN NULL::character varying::text
            ELSE deals."BE60F938694BD15D2BBF47A8342D69A83082C29B"
        END AS longitude
  , deals."81472C486FBF5AD95383DB096AC59F096B8712B2" AS link_to_underwriting_asana
  , deals."38A93B860DE3CEAA65CE826EAB667111F22C3369" AS renewal
  , l.LOST_REASON_LABEL AS LOST_REASON_LABEL
  , deals.EMAIL_MESSAGES_COUNT
  , REGEXP_SUBSTR(deals.formatted_value, '\\d{1,9}') AS deal_value
FROM dragonfly_pipedrive_raw_106.deals AS deals
LEFT JOIN dragonfly_pipedrive.city AS city ON city.id::character varying::text = deals."16558846F5A585173CA79C5D49C174BDA3988DE5"
     LEFT JOIN pipedrive.stage AS new_stages ON new_stages.id = deals.stage_id and to_date(deals.add_time) >= '2021-04-09'
     LEFT JOIN utils.pipedrive_stages_apr_2021 AS old_stages ON old_stages.id = deals.stage_id and to_date(deals.add_time) < '2021-04-09'
     LEFT JOIN dragonfly_pipedrive_raw_106.persons AS persons ON deals."DEE0796BD7C20B4302AF0B0C6AB14B48F1F48704" = persons.id::text
     LEFT JOIN dragonfly_pipedrive.lead_type AS lead_type ON deals."C35C20CF98DAD99F6BCE6F948F4CA1942BDAEB63" = lead_type.id::text
     LEFT JOIN utils.property_type AS property_type ON deals."C46F6C80DD6A81DF86765F94073D0CB55F2FACFC" = property_type.id::text
     LEFT JOIN utils.deals_lost_reason_labels AS l ON lower(deals.lost_reason) = lower(l.LOST_REASON)
WHERE deals.deleted = FALSE AND deals.pipeline_id = 1;
