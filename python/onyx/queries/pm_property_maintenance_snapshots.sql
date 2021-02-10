SELECT
  record_type,
  brand_code,
  property_id,
  case when dw_action_code = 'D' then 'D' --deleted
       when dw_action_code in ('U','Y') and life_status in ('signed') then 'O' --offline
       else action_code end as action_code, -- default is U i.e. add A or replace R
  property_name,
  address_line_1,
  city_name,
  left(trim(state_code),3) as state_code,
  left(trim(country_code),2) as country_code,
  postal_code,
  telephone_number,
  email_address,
  invoice_delivery_method,
  direct_debit
FROM {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE
WHERE life_status <> 'dead'
