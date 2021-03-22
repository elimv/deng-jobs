MERGE INTO {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE t
USING
(
  SELECT
    coalesce(tpm.record_type,src.record_type)                           as record_type ,
    coalesce(tpm.brand_code, src.brand_code)                            as brand_code,
    coalesce(tpm.property_id, src.property_id)                          as property_id ,
    coalesce(tpm.action_code, src.action_code)                          as action_code,
    coalesce(tpm.property_name, src.property_name)                      as property_name,
    coalesce(tpm.address_line_1, src.address_line_1)                    as address_line_1,
    coalesce(tpm.address_line_2, src.address_line_2)                    as address_line_2,
    coalesce(tpm.city_name, src.city_name)                              as city_name,
    coalesce(tpm.state_code, src.state_code)                            as state_code,
    coalesce(tpm.country_code, src.country_code)                        as country_code,
    coalesce(tpm.postal_code, src.postal_code)                          as postal_code,
    coalesce(tpm.telephone_number, src.telephone_number)                as telephone_number,
    coalesce(tpm.hotel_tax_id, src.hotel_tax_id)                        as hotel_tax_id,
    coalesce(tpm.fax_number, src.fax_number)                            as fax_number,
    coalesce(tpm.property_funding_currency, src.property_funding_currency) as property_funding_currency,
    coalesce(tpm.property_invoice_currency, src.property_invoice_currency) as property_invoice_currency,
    coalesce(tpm.email_address, src.email_address)                      as email_address,
    coalesce(tpm.invoice_delivery_method, src.invoice_delivery_method)  as invoice_delivery_method,
    coalesce(tpm.direct_debit, src.direct_debit)                        as direct_debit,
    coalesce(tpm.location_id, src.location_id)                          as location_id,
    coalesce(tpm.effective_start_date, src.effective_start_date)        as effective_start_date,
    coalesce(tpm.effective_termination_date, src.effective_termination_date) as effective_termination_date,
    coalesce(tpm.property_license_number, src.property_license_number)  as property_license_number,
    coalesce(tpm.sub_brand, src.sub_brand)                              as sub_brand,
    coalesce(tpm.entity_number, src.entity_number)                      as entity_number,
    coalesce(tpm.site_sequence_number, src.site_sequence_number)        as site_sequence_number,
    coalesce(tpm.exception_start_date, src.exception_start_date)        as exception_start_date,
    coalesce(tpm.exception_end_date, src.exception_end_date)            as exception_end_date,
    coalesce(tpm.vat_invoice_flag, src.vat_invoice_flag)                as vat_invoice_flag,
    coalesce(tpm.funding_flag, src.funding_flag)                        as funding_flag,
    coalesce(tpm.record_end, src.record_end)                            as record_end,
    coalesce(tpm.life_status, src.life_status)                          as life_status,
    coalesce(tpm.dw_insert_dt, to_date('{{ snapshot_date }}','YYYY-MM-DD')) as dw_insert_dt,
    coalesce(tpm.dw_update_dt, to_date('{{ snapshot_date }}','YYYY-MM-DD')) as dw_update_dt,
    case when src.property_id is null then 'D' else 'Y' end as dw_action_code -- D: deleted in src Y: present earlier
  FROM {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE tpm
  FULL OUTER JOIN
   (
     SELECT pm.*, du.life_status
     FROM {{ prod_repl_db }}.ONYX.PM_PROPERTY_MAINTENANCE pm
     JOIN {{ prod_repl_db }}.CORE_DATA_MODELS.DIM_UNIT du
       ON pm.property_id = to_varchar(du.id)
        and pm.property_name = du.internal_ref
   ) src ON tpm.record_type = src.record_type
      and tpm.brand_code = src.brand_code
      and tpm.property_id = src.property_id
      and tpm.property_name = src.property_name
      and tpm.address_line_1 = src.address_line_1
      and tpm.address_line_2 = src.address_line_2
      and tpm.city_name = src.city_name
      and tpm.state_code = src.state_code
      and tpm.country_code = src.country_code
      and tpm.postal_code = src.postal_code
      and tpm.telephone_number = src.telephone_number
      and tpm.hotel_tax_id = src.hotel_tax_id
      and tpm.fax_number = src.fax_number
      and tpm.property_funding_currency = src.property_funding_currency
      and tpm.property_invoice_currency = src.property_invoice_currency
      and tpm.email_address = src.email_address
      and tpm.invoice_delivery_method = src.invoice_delivery_method
      and tpm.direct_debit = src.direct_debit
      and tpm.location_id = src.location_id
      and tpm.effective_start_date = src.effective_start_date
      and tpm.effective_termination_date = src.effective_termination_date
      and tpm.property_license_number = src.property_license_number
      and tpm.sub_brand = src.sub_brand
      and tpm.entity_number = src.entity_number
      and tpm.site_sequence_number = src.site_sequence_number
      and tpm.exception_start_date = src.exception_start_date
      and tpm.exception_end_date = src.exception_end_date
      and tpm.vat_invoice_flag = src.vat_invoice_flag
      and tpm.funding_flag = src.funding_flag
      and tpm.record_end = src.record_end
) s ON t.record_type = s.record_type
    and t.brand_code = s.brand_code
    and t.property_id = s.property_id
    and t.property_name = s.property_name
    and t.address_line_1 = s.address_line_1
    and t.address_line_2 = s.address_line_2
    and t.city_name = s.city_name
    and t.state_code = s.state_code
    and t.country_code = s.country_code
    and t.postal_code = s.postal_code
    and t.telephone_number = s.telephone_number
    and t.hotel_tax_id = s.hotel_tax_id
    and t.fax_number = s.fax_number
    and t.property_funding_currency = s.property_funding_currency
    and t.property_invoice_currency = s.property_invoice_currency
    and t.email_address = s.email_address
    and t.invoice_delivery_method = s.invoice_delivery_method
    and t.direct_debit = s.direct_debit
    and t.location_id = s.location_id
    and t.effective_start_date = s.effective_start_date
    and t.effective_termination_date = s.effective_termination_date
    and t.property_license_number = s.property_license_number
    and t.sub_brand = s.sub_brand
    and t.entity_number = s.entity_number
    and t.site_sequence_number = s.site_sequence_number
    and t.exception_start_date = s.exception_start_date
    and t.exception_end_date = s.exception_end_date
    and t.vat_invoice_flag = s.vat_invoice_flag
    and t.funding_flag = s.funding_flag
    and t.record_end = s.record_end
WHEN MATCHED THEN UPDATE
SET t.life_status = s.life_status,
    t.dw_insert_dt = s.dw_insert_dt,
    t.dw_update_dt = s.dw_update_dt,
    t.dw_action_code = s.dw_action_code
WHEN NOT MATCHED THEN INSERT
    (
    record_type,
    brand_code,
    property_id,
    action_code,
    property_name,
    address_line_1,
    address_line_2,
    city_name,
    state_code,
    country_code,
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
    effective_start_date,
    effective_termination_date,
    property_license_number,
    sub_brand,
    entity_number,
    site_sequence_number,
    exception_start_date,
    exception_end_date,
    vat_invoice_flag,
    funding_flag,
    record_end,
    life_status,
    dw_insert_dt,
    dw_update_dt,
    dw_action_code
    )
VALUES
    (
    s.record_type,
    s.brand_code,
    s.property_id,
    s.action_code,
    s.property_name,
    s.address_line_1,
    s.address_line_2,
    s.city_name,
    s.state_code,
    s.country_code,
    s.postal_code,
    s.telephone_number,
    s.hotel_tax_id,
    s.fax_number,
    s.property_funding_currency,
    s.property_invoice_currency,
    s.email_address,
    s.invoice_delivery_method,
    s.direct_debit,
    s.location_id,
    s.effective_start_date,
    s.effective_termination_date,
    s.property_license_number,
    s.sub_brand,
    s.entity_number,
    s.site_sequence_number,
    s.exception_start_date,
    s.exception_end_date,
    s.vat_invoice_flag,
    s.funding_flag,
    s.record_end,
    s.life_status,
    to_date('{{ snapshot_date }}','YYYY-MM-DD'),
    to_date('{{ snapshot_date }}','YYYY-MM-DD'),
    'U'
    )