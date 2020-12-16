{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

with journal_entry as 
(
SELECT
r.netsuite_unit_id
,r.sonder_unit_id
,r.internal_ref
,r.netsuite_building_id
,r.sonder_building_id
,r.building_ref
,r.floor
,r.city
,r.location_name
,r.account_number
,r.account_description
,r.contract_start_date
,r.contract_end_date
,r.payment_structure_id
,r.payment_structure_start_date
,r.payment_structure_end_date
,r.payment_cycle_name
,r.document_number
,r.transaction_id
,r.transaction_line_id
,r.currency
,r.actual_amount
,r.actual_amount_local
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.is_reversal
,r.memo
,r.description
,r.bill_date
,r.bill_period
,r.bill_payment_date
,monthname(r.bill_payment_date)||' '||year(r.bill_payment_date) as bill_payment_period
,regexp_substr(r.memo,'\\S{3}''')||regexp_substr(r.memo,'\\d{2}') as memo_date
,NVL(try_to_date('20'||regexp_substr(r.memo,'\\d{2}')||'-'||substr(regexp_substr(r.memo,'\\S{3}'''),0,3)||'-01','YYYY-MON-DD'),
        try_to_date('20'||regexp_substr(r.memo,'\\d{2}')||'-'||substr(regexp_substr(r.memo,'\\S{3}-'),0,3)||'-01','YYYY-MON-DD'))as new_memo_date 
,try_to_date('01 '||bill_period,'DD MON YYYY') as new_bill_period
,datediff(month,new_bill_period,new_memo_date) as new_diff
,CASE WHEN (r.memo like '%Prepaid Rent Adjusting Entries%' or r.memo like '%Prepaid Rent Reclass Entry%' or r.memo like '%Prepaid Rent AP Reclassification%' or r.memo like '%Prepaid Rent AP Reclass%' or r.memo like '%Prepaid Rent Adjusting Entry%') 
		 and new_diff >= 0
		  THEN date_trunc('MONTH',add_months(r.bill_date::date, 1))		
    WHEN (r.memo is NULL AND date_trunc('month',r.bill_payment_date) > date_trunc('month',r.bill_date))
      THEN r.bill_payment_date 
    ELSE r.bill_date END as new_expense_recognition_date
,monthname(new_expense_recognition_date)||' '||year(new_expense_recognition_date) as new_expense_recognition_period
,CASE WHEN ((r.memo like '% AP %') OR (r.memo is NULL and UPPER(r.description) like 'VEN%' ) OR (lower(r.memo) like '%reclass%' and r.actual_amount_local > 0 )
           OR (r.memo is NULL and r.description like '% AP %' )	OR (r.memo is NULL AND lower(r.description) like '%reclass%' and r.actual_amount_local > 0 ))
      THEN 'Cash'
      ELSE 'Non-Cash' END AS cash_effect
,r.due_date
,r.date_synced 
FROM {{ref('fact_rent_actuals_stage')}} r
--FROM prod_repl.core_data_models.fact_rent_actuals r
WHERE transaction_type in ('Journal')
)

SELECT
r.netsuite_unit_id
,r.sonder_unit_id
,r.internal_ref
,r.netsuite_building_id
,r.sonder_building_id
,r.building_ref
,r.floor
,r.city
,r.location_name
,r.account_number
,r.account_description
,r.contract_start_date
,r.contract_end_date
,r.payment_structure_id
,r.payment_structure_start_date
,r.payment_structure_end_date
,r.payment_cycle_name
,r.document_number
,r.transaction_id
,r.transaction_line_id
,r.currency
,r.actual_amount
,r.actual_amount_local
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.is_reversal
,r.memo
,r.description
,r.bill_date
,r.bill_period
,r.new_expense_recognition_date as expense_recognition_date
,r.new_expense_recognition_period as expense_recognition_period
,r.cash_effect
,r.due_date
,r.date_synced 
FROM journal_entry r

UNION ALL

SELECT
r.netsuite_unit_id
,r.sonder_unit_id
,r.internal_ref
,r.netsuite_building_id
,r.sonder_building_id
,r.building_ref
,r.floor
,r.city
,r.location_name
,r.account_number
,r.account_description
,r.contract_start_date
,r.contract_end_date
,r.payment_structure_id
,r.payment_structure_start_date
,r.payment_structure_end_date
,r.payment_cycle_name
,r.document_number
,r.transaction_id
,r.transaction_line_id
,r.currency
,r.actual_amount
,r.actual_amount_local
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.is_reversal
,r.memo
,r.description
,r.bill_date
,r.bill_period
,r.expense_recognition_date
,r.expense_recognition_period
,NULL as cash_effect
,r.due_date
,r.date_synced 
FROM {{ref('fact_rent_actuals_stage')}} r
WHERE transaction_type in ('Deposit')



