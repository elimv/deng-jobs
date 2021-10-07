MERGE INTO {{ dwh_db }}.ONYX_AUDIT.TRACKER_PR_PAYMENT_RECORD t
USING
(
  SELECT
    coalesce(pr.RECORD_TYPE,tpr.RECORD_TYPE) as RECORD_TYPE,
    coalesce(pr.PAYMENT_RECORD_TYPE,tpr.PAYMENT_RECORD_TYPE) as PAYMENT_RECORD_TYPE,
    coalesce(pr.ACTION_CODE,tpr.ACTION_CODE) as ACTION_CODE,
    coalesce(pr.PAYMENT_RECORD_NUMBER,tpr.PAYMENT_RECORD_NUMBER) as PAYMENT_RECORD_NUMBER,
    coalesce(pr.BRAND_CODE,tpr.BRAND_CODE) as BRAND_CODE,
    coalesce(pr.PROPERTY_ID,tpr.PROPERTY_ID) as PROPERTY_ID,
    coalesce(pr.BOOKING_SOURCE,tpr.BOOKING_SOURCE) as BOOKING_SOURCE,
    coalesce(pr.PRIMARY_CONFIRMATION_NUMBER,tpr.PRIMARY_CONFIRMATION_NUMBER) as PRIMARY_CONFIRMATION_NUMBER,
    coalesce(pr.SECONDARY_CONFIRMATION_NUMBER,tpr.SECONDARY_CONFIRMATION_NUMBER) as SECONDARY_CONFIRMATION_NUMBER,
    coalesce(pr.CANCELLATION_NUMBER,tpr.CANCELLATION_NUMBER) as CANCELLATION_NUMBER,
    coalesce(pr.CANCELLATION_ORIGINATION_CODE,tpr.CANCELLATION_ORIGINATION_CODE) as CANCELLATION_ORIGINATION_CODE,
    coalesce(pr.CORPORATE_ID_NUMBER,tpr.CORPORATE_ID_NUMBER) as CORPORATE_ID_NUMBER,
    coalesce(pr.AGENCY_ID,tpr.AGENCY_ID) as AGENCY_ID,
    coalesce(pr.GUEST_LAST_NAME,tpr.GUEST_LAST_NAME) as GUEST_LAST_NAME,
    coalesce(pr.GUEST_FIRST_NAME,tpr.GUEST_FIRST_NAME) as GUEST_FIRST_NAME,
    coalesce(pr.PNR_NUMBER,tpr.PNR_NUMBER) as PNR_NUMBER,
    coalesce(pr.GNR_NUMBER,tpr.GNR_NUMBER) as GNR_NUMBER,
    coalesce(pr.GNR_SEQUENCE,tpr.GNR_SEQUENCE) as GNR_SEQUENCE,
    coalesce(pr.RECORD_STATUS_CODE,tpr.RECORD_STATUS_CODE) as RECORD_STATUS_CODE,
    coalesce(pr.RECORD_REASON_CODE,tpr.RECORD_REASON_CODE) as RECORD_REASON_CODE,
    coalesce(pr.ARRIVAL_DATE,tpr.ARRIVAL_DATE) as ARRIVAL_DATE,
    coalesce(pr.DEPARTURE_DATE,tpr.DEPARTURE_DATE) as DEPARTURE_DATE,
    coalesce(pr.BOOKING_DATE,tpr.BOOKING_DATE) as BOOKING_DATE,
    coalesce(pr.ROOM_TYPE,tpr.ROOM_TYPE) as ROOM_TYPE,
    coalesce(pr.NUMBER_OF_NIGHTS,tpr.NUMBER_OF_NIGHTS) as NUMBER_OF_NIGHTS,
    coalesce(pr.NUMBER_OF_ROOMS,tpr.NUMBER_OF_ROOMS) as NUMBER_OF_ROOMS,
    coalesce(pr.TOTAL_REVENUE,tpr.TOTAL_REVENUE) as TOTAL_REVENUE,
    coalesce(pr.GROSS_COMMISSION_DUE,tpr.GROSS_COMMISSION_DUE) as GROSS_COMMISSION_DUE,
    coalesce(pr.ADJUSTMENT_AMOUNT,tpr.ADJUSTMENT_AMOUNT) as ADJUSTMENT_AMOUNT,
    coalesce(pr.NET_COMMISSION_DUE,tpr.NET_COMMISSION_DUE) as NET_COMMISSION_DUE,
    coalesce(pr.COMMISSION_PERCENTAGE,tpr.COMMISSION_PERCENTAGE) as COMMISSION_PERCENTAGE,
    coalesce(pr.COMMISSION_FLAT_AMOUNT,tpr.COMMISSION_FLAT_AMOUNT) as COMMISSION_FLAT_AMOUNT,
    coalesce(pr.TRANSACTION_CURRENCY_CODE,tpr.TRANSACTION_CURRENCY_CODE) as TRANSACTION_CURRENCY_CODE,
    coalesce(pr.TOTAL_TAX_RECORDS,tpr.TOTAL_TAX_RECORDS) as TOTAL_TAX_RECORDS,
    coalesce(pr.TOTAL_TAX_AMOUNT,tpr.TOTAL_TAX_AMOUNT) as TOTAL_TAX_AMOUNT,
    coalesce(pr.RATE_PLAN_CODE,tpr.RATE_PLAN_CODE) as RATE_PLAN_CODE,
    coalesce(pr.PROMOTION_CODE,tpr.PROMOTION_CODE) as PROMOTION_CODE,
    coalesce(tpr.DW_INSERT_DT,to_date('{{ snapshot_date }}','YYYY-MM-DD')) as DW_INSERT_DT,
    coalesce(tpr.DW_UPDATE_DT,to_date('{{ snapshot_date }}','YYYY-MM-DD')) as DW_UPDATE_DT,
    case when tpr.PRIMARY_CONFIRMATION_NUMBER is null then 'A' else 'U' end as dw_action_code -- A: if the inquiry is new U: present earlier
  FROM {{ dwh_db }}.ONYX_AUDIT.TRACKER_PR_PAYMENT_RECORD tpr
  RIGHT OUTER JOIN {{ prod_repl_db }}.ONYX.PR_PAYMENT_RECORD pr
      ON tpr.record_type = pr.record_type
      and tpr.payment_record_type = pr.payment_record_type
      and tpr.payment_record_number = pr.payment_record_number
      and tpr.brand_code = pr.brand_code
      and tpr.property_id = pr.property_id
      and tpr.booking_source = pr.booking_source
      and tpr.primary_confirmation_number = pr.primary_confirmation_number
      and tpr.agency_id = pr.agency_id
      and tpr.guest_last_name = pr.guest_last_name
) s   ON t.record_type = s.record_type
      and t.payment_record_type = s.payment_record_type
      and t.payment_record_number = s.payment_record_number
      and t.brand_code = s.brand_code
      and t.property_id = s.property_id
      and t.booking_source = s.booking_source
      and t.primary_confirmation_number = s.primary_confirmation_number
      and t.agency_id = s.agency_id
      and t.guest_last_name = s.guest_last_name
WHEN MATCHED AND t.total_revenue <> s.total_revenue 
THEN UPDATE
SET t.adjustment_amount = LPAD((s.total_revenue - t.total_revenue), 15, 0),
    t.total_revenue = s.total_revenue,
    t.record_status_code = 6,
    -- Since we formatting the commission percentage in pr_payment_record (10.5% goes as 105000)
    t.net_commission_due = LPAD(REPLACE((s.total_revenue - t.total_revenue) * (s.commission_percentage/1000000), '.', ''), 15, 0),
    t.dw_update_dt = to_date('{{ snapshot_date }}','YYYY-MM-DD'),
    t.dw_action_code = s.dw_action_code
WHEN NOT MATCHED THEN INSERT
    (
      RECORD_TYPE,
      PAYMENT_RECORD_TYPE,
      ACTION_CODE,
      PAYMENT_RECORD_NUMBER,
      BRAND_CODE,
      PROPERTY_ID,
      BOOKING_SOURCE,
      PRIMARY_CONFIRMATION_NUMBER,
      SECONDARY_CONFIRMATION_NUMBER,
      CANCELLATION_NUMBER,
      CANCELLATION_ORIGINATION_CODE,
      CORPORATE_ID_NUMBER,
      AGENCY_ID,
      GUEST_LAST_NAME,
      GUEST_FIRST_NAME,
      PNR_NUMBER,
      GNR_NUMBER,
      GNR_SEQUENCE,
      RECORD_STATUS_CODE,
      RECORD_REASON_CODE,
      ARRIVAL_DATE,
      DEPARTURE_DATE,
      BOOKING_DATE,
      ROOM_TYPE,
      NUMBER_OF_NIGHTS,
      NUMBER_OF_ROOMS,
      TOTAL_REVENUE,
      GROSS_COMMISSION_DUE,
      ADJUSTMENT_AMOUNT,
      NET_COMMISSION_DUE,
      COMMISSION_PERCENTAGE,
      COMMISSION_FLAT_AMOUNT,
      TRANSACTION_CURRENCY_CODE,
      TOTAL_TAX_RECORDS,
      TOTAL_TAX_AMOUNT,
      RATE_PLAN_CODE,
      PROMOTION_CODE,
      DW_INSERT_DT,
      DW_UPDATE_DT,
      DW_ACTION_CODE
)
VALUES
    (
      S.RECORD_TYPE,
      S.PAYMENT_RECORD_TYPE,
      S.ACTION_CODE,
      S.PAYMENT_RECORD_NUMBER,
      S.BRAND_CODE,
      S.PROPERTY_ID,
      S.BOOKING_SOURCE,
      S.PRIMARY_CONFIRMATION_NUMBER,
      S.SECONDARY_CONFIRMATION_NUMBER,
      S.CANCELLATION_NUMBER,
      S.CANCELLATION_ORIGINATION_CODE,
      S.CORPORATE_ID_NUMBER,
      S.AGENCY_ID,
      S.GUEST_LAST_NAME,
      S.GUEST_FIRST_NAME,
      S.PNR_NUMBER,
      S.GNR_NUMBER,
      S.GNR_SEQUENCE,
      S.RECORD_STATUS_CODE,
      S.RECORD_REASON_CODE,
      S.ARRIVAL_DATE,
      S.DEPARTURE_DATE,
      S.BOOKING_DATE,
      S.ROOM_TYPE,
      S.NUMBER_OF_NIGHTS,
      S.NUMBER_OF_ROOMS,
      S.TOTAL_REVENUE,
      S.GROSS_COMMISSION_DUE,
      S.ADJUSTMENT_AMOUNT,
      S.NET_COMMISSION_DUE,
      S.COMMISSION_PERCENTAGE,
      S.COMMISSION_FLAT_AMOUNT,
      S.TRANSACTION_CURRENCY_CODE,
      S.TOTAL_TAX_RECORDS,
      S.TOTAL_TAX_AMOUNT,
      S.RATE_PLAN_CODE,
      S.PROMOTION_CODE,
      to_date('{{ snapshot_date }}','YYYY-MM-DD'),
      to_date('{{ snapshot_date }}','YYYY-MM-DD'),
      S.DW_ACTION_CODE
    )