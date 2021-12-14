MERGE INTO {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE t
USING
(
    SELECT
    --coalesce is needed for cases when the unit is no longer in dim_unit
    coalesce(src.record_type,tpm.record_type)                           as record_type ,
    coalesce(src.brand_code, tpm.brand_code)                            as brand_code,
    coalesce(src.property_id, tpm.property_id)                          as property_id ,
    --this accounts for case when unit is no longer present in dim_unit table.
    coalesce(src.action_code,'D')                                       as action_code,
    coalesce(src.property_name, tpm.property_name)                      as property_name,
    coalesce(src.address_line_1, tpm.address_line_1)                    as address_line_1,
    coalesce(src.address_line_2, tpm.address_line_2)                    as address_line_2,
    coalesce(src.city_name, tpm.city_name)                              as city_name,
    coalesce(src.state_code, tpm.state_code)                            as state_code,
    coalesce(src.country_code, tpm.country_code)                        as country_code,
    coalesce(src.postal_code, tpm.postal_code)                          as postal_code,
    coalesce(src.telephone_number, tpm.telephone_number)                as telephone_number,
    coalesce(src.hotel_tax_id, tpm.hotel_tax_id)                        as hotel_tax_id,
    coalesce(src.fax_number, tpm.fax_number)                            as fax_number,
    coalesce(src.property_funding_currency, tpm.property_funding_currency) as property_funding_currency,
    coalesce(src.property_invoice_currency, tpm.property_invoice_currency) as property_invoice_currency,
    coalesce(src.email_address, tpm.email_address)                      as email_address,
    coalesce(src.invoice_delivery_method, tpm.invoice_delivery_method)  as invoice_delivery_method,
    coalesce(src.direct_debit, tpm.direct_debit)                        as direct_debit,
    coalesce(src.location_id, tpm.location_id)                          as location_id,
    coalesce(src.effective_start_date, tpm.effective_start_date)        as effective_start_date,
    coalesce(src.effective_termination_date, tpm.effective_termination_date) as effective_termination_date,
    coalesce(src.property_license_number, tpm.property_license_number)  as property_license_number,
    coalesce(src.sub_brand, tpm.sub_brand)                              as sub_brand,
    coalesce(src.entity_number, tpm.entity_number)                      as entity_number,
    coalesce(src.site_sequence_number, tpm.site_sequence_number)        as site_sequence_number,
    coalesce(src.exception_start_date, tpm.exception_start_date)        as exception_start_date,
    coalesce(src.exception_end_date, tpm.exception_end_date)            as exception_end_date,
    coalesce(src.vat_invoice_flag, tpm.vat_invoice_flag)                as vat_invoice_flag,
    coalesce(src.funding_flag, tpm.funding_flag)                        as funding_flag,
    coalesce(du.life_status, tpm.life_status)                          as life_status,
    coalesce(to_date('{{ snapshot_date }}','YYYY-MM-DD'), tpm.dw_insert_dt) as dw_insert_dt,
    coalesce(to_date('{{ snapshot_date }}','YYYY-MM-DD'), tpm.dw_update_dt) as dw_update_dt,
    --Deleted records need to be sent with action_code = 'D' once only. This is done using dw_action_code which is set
    --to 'Y' for all records which are to be sent and 'D' for records not to be sent. The snapshot table filters for tracker records where dw_action_code<>'D
    --dw_action_code is set to 'D' for records which already had action_code='D'
    case when coalesce(src.action_code,'D') = 'D' and coalesce(tpm.action_code,'U') ='D' then 'D'
         else 'Y'
    end as dw_action_code
    FROM
    {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE tpm
    FULL OUTER JOIN
    {{ prod_repl_db }}.ONYX.PM_PROPERTY_MAINTENANCE src 
    ON tpm.property_id = src.property_id
    LEFT JOIN
    {{ prod_repl_db }}.CORE_DATA_MODELS.DIM_UNIT du
    ON src.property_id = to_varchar(du.id)
   ) s
  ON t.property_id = s.property_id
  WHEN MATCHED
  AND NOT(
    equal_null(t.record_type,s.record_type)
    and equal_null(t.brand_code,s.brand_code)
    and equal_null(t.action_code,s.action_code)
    and equal_null(t.property_name,s.property_name)
    and equal_null(t.address_line_1,s.address_line_1)
    and equal_null(t.address_line_2,s.address_line_2)
    and equal_null(t.city_name,s.city_name)
    and equal_null(t.state_code,s.state_code)
    and equal_null(t.country_code,s.country_code)
    and equal_null(t.postal_code,s.postal_code)
    and equal_null(t.telephone_number,s.telephone_number)
    and equal_null(t.hotel_tax_id,s.hotel_tax_id)
    and equal_null(t.fax_number,s.fax_number)
    and equal_null(t.property_funding_currency,s.property_funding_currency)
    and equal_null(t.property_invoice_currency,s.property_invoice_currency)
    and equal_null(t.email_address,s.email_address)
    and equal_null(t.invoice_delivery_method,s.invoice_delivery_method)
    and equal_null(t.direct_debit,s.direct_debit)
    and equal_null(t.location_id,s.location_id)
    and equal_null(t.effective_start_date,s.effective_start_date)
    and equal_null(t.effective_termination_date,s.effective_termination_date)
    and equal_null(t.property_license_number,s.property_license_number)
    and equal_null(t.sub_brand,s.sub_brand)
    and equal_null(t.entity_number,s.entity_number)
    and equal_null(t.site_sequence_number,s.site_sequence_number)
    and equal_null(t.exception_start_date,s.exception_start_date)
    and equal_null(t.exception_end_date,s.exception_end_date)
    and equal_null(t.vat_invoice_flag,s.vat_invoice_flag)
    and equal_null(t.funding_flag,s.funding_flag)
    and equal_null(t.life_status,s.life_status)\
    and equal_null(t.dw_action_code,s.dw_action_code)
  )
 THEN UPDATE
 SET t.record_type = s.record_type,
    t.brand_code = s.brand_code,
    t.action_code = s.action_code,
    t.property_name = s.property_name,
    t.address_line_1 = s.address_line_1,
    t.address_line_2 = s.address_line_2,
    t.city_name = s.city_name,
    t.state_code = s.state_code,
    t.country_code = s.country_code,
    t.postal_code = s.postal_code,
    t.telephone_number = s.telephone_number,
    t.hotel_tax_id = s.hotel_tax_id,
    t.fax_number = s.fax_number,
    t.property_funding_currency = s.property_funding_currency,
    t.property_invoice_currency = s.property_invoice_currency,
    t.email_address = s.email_address,
    t.invoice_delivery_method = s.invoice_delivery_method,
    t.direct_debit = s.direct_debit,
    t.location_id = s.location_id,
    t.effective_start_date = s.effective_start_date,
    t.effective_termination_date = s.effective_termination_date,
    t.property_license_number = s.property_license_number,
    t.sub_brand = s.sub_brand,
    t.entity_number = s.entity_number,
    t.site_sequence_number = s.site_sequence_number,
    t.exception_start_date = s.exception_start_date,
    t.exception_end_date = s.exception_end_date,
    t.vat_invoice_flag = s.vat_invoice_flag,
    t.funding_flag = s.funding_flag,
    t.life_status = s.life_status,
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
    s.life_status,
    s.dw_insert_dt,
    s.dw_update_dt,
    'Y'
    )