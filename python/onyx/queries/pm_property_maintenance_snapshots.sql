SELECT
  record_type,
  brand_code,
  property_id,
  case when dw_action_code in ('D') then 'D' --deleted
       when dw_action_code in ('U','Y') and life_status in ('signed') then 'O' --offline
       else action_code end as action_code, -- default is U i.e. add A or replace R
  property_name,
  address_line_1,
  address_line_2,
  city_name,
  left(trim(state_code),3) as state_code,
  left(trim(country_code),2) as country_code,
  postal_code,
  telephone_number,
  hotel_tax_id,
  fax_number,
  property_funding_currency,
  property_invoice_currency,
  email_address,
  invoice_delivery_method,
  direct_debit,
  location_id,
  case when effective_start_date = to_date('1999-12-31') then null else effective_start_date end as effective_start_date,
  case when effective_termination_date = to_date('1999-12-31') then null else effective_termination_date end as effective_termination_date,
  property_license_number,
  sub_brand,
  entity_number,
  site_sequence_number,
  case when exception_start_date = to_date('1999-12-31') then null else exception_start_date end as exception_start_date,
  case when exception_end_date = to_date('1999-12-31') then null else exception_end_date end as exception_end_date,
  vat_invoice_flag,
  funding_flag,
  record_end
FROM {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE
WHERE life_status <> 'dead'
