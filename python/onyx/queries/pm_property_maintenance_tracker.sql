MERGE INTO {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE t
USING
(
  SELECT
    coalesce(tpm.record_type,src.record_type) as record_type ,
    coalesce(tpm.brand_code, src.brand_code) as brand_code,
    coalesce(tpm.property_id, src.property_id) as property_id ,
    coalesce(tpm.action_code, src.action_code) as action_code,
    coalesce(tpm.property_name, src.property_name) as property_name,
    coalesce(tpm.address_line_1, src.address_line_1) as address_line_1,
    coalesce(tpm.city_name, src.city_name) as city_name,
    coalesce(tpm.state_code, src.state_code) as state_code,
    coalesce(tpm.country_code, src.country_code) as country_code,
    coalesce(tpm.postal_code, src.postal_code) as postal_code,
    coalesce(tpm.telephone_number, src.telephone_number) as telephone_number,
    coalesce(tpm.email_address, src.email_address) as email_address,
    coalesce(tpm.invoice_delivery_method, src.invoice_delivery_method) as invoice_delivery_method,
    coalesce(tpm.direct_debit, src.direct_debit) as direct_debit,
    coalesce(tpm.life_status, src.life_status) as life_status,
    coalesce(tpm.dw_insert_dt, to_date('{{ snapshot_date }}','YYYY-MM-DD')) as dw_insert_dt,
    coalesce(tpm.dw_update_dt, to_date('{{ snapshot_date }}','YYYY-MM-DD')) as dw_update_dt,
    case when src.property_id is null then 'D' else 'Y' end as dw_action_code -- D: deleted in src Y: present earlier
  FROM {{ dwh_db }}.ONYX_AUDIT.TRACKER_PM_PROPERTY_MAINTENANCE tpm
  FULL OUTER JOIN
   (
     SELECT pm.*, du.life_status
     FROM {{ prod_repl_db }}.ONYX.PM_PROPERTY_MAINTENANCE pm
     JOIN {{ prod_repl_db }}.CORE_DATA_MODELS.DIM_UNIT du
       ON pm.property_id = lpad(du.id, 10, 0)
        and pm.property_name = du.internal_ref
   ) src ON tpm.record_type = src.record_type
      and tpm.brand_code = src.brand_code
      and tpm.property_id = src.property_id
      and tpm.property_name = src.property_name
      and tpm.address_line_1 = src.address_line_1
      and tpm.city_name = src.city_name
      and tpm.state_code = src.state_code
      and tpm.country_code = src.country_code
      and tpm.postal_code = src.postal_code
      and tpm.telephone_number = src.telephone_number
      and tpm.email_address = src.email_address
      and tpm.invoice_delivery_method = src.invoice_delivery_method
      and tpm.direct_debit = src.direct_debit
) s ON t.record_type = s.record_type
    and t.brand_code = s.brand_code
    and t.property_id = s.property_id
    and t.property_name = s.property_name
    and t.address_line_1 = s.address_line_1
    and t.city_name = s.city_name
    and t.state_code = s.state_code
    and t.country_code = s.country_code
    and t.postal_code = s.postal_code
    and t.telephone_number = s.telephone_number
    and t.email_address = s.email_address
    and t.invoice_delivery_method = s.invoice_delivery_method
    and t.direct_debit = s.direct_debit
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
    city_name,
    state_code,
    country_code,
    postal_code,
    telephone_number,
    email_address,
    invoice_delivery_method,
    direct_debit,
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
    s.city_name,
    s.state_code,
    s.country_code,
    s.postal_code,
    s.telephone_number,
    s.email_address,
    s.invoice_delivery_method,
    s.direct_debit,
    s.life_status,
    to_date('{{ snapshot_date }}','YYYY-MM-DD'),
    to_date('{{ snapshot_date }}','YYYY-MM-DD'),
    'U'
    )