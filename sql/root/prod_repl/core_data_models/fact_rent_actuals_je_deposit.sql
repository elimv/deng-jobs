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
--,r.bill_period
,monthname(r.bill_date)||' '||year(r.bill_date) as bill_period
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
   -- WHEN (r.memo is NULL AND date_trunc('month',r.bill_payment_date) > date_trunc('month',r.bill_date))
   --   THEN r.bill_payment_date 
      ELSE r.bill_date END as new_expense_recognition_date
,monthname(new_expense_recognition_date)||' '||year(new_expense_recognition_date) as new_expense_recognition_period
,CASE WHEN (r.memo like '% AP %' OR r.memo like '%AP Reclass%' OR (r.memo is NULL and UPPER(r.description) like 'VEN%' ) OR ((lower(r.memo) like '%reclass%' AND NOT (r.memo like '%AP Reclass%')) and r.actual_amount_local > 0  )
            OR (r.memo is NULL and r.description like '% AP %' )	OR (r.memo is NULL AND lower(r.description) like '%reclass%' and r.actual_amount_local > 0 ))
      THEN 'Cash'
      ELSE 'Non-Cash' END AS cash_effect
,r.due_date
,r.date_synced 
,CASE WHEN r.actual_amount >= 0 THEN 1
 ELSE 0 END as SIGN_FLAG
FROM {{ref('fact_rent_actuals_stage')}} r
WHERE transaction_type in ('Journal')
),
accounting_cash_effect as
(
SELECT DISTINCT j.document_number
,j.internal_ref
,j.expense_recognition_date as acc_expense_recognition_date
,j.cash_effect as cash_effect
,j.actual_amount
,j.actual_amount_local
,CASE WHEN j.actual_amount >= 0 THEN 1
 ELSE 0 END as SIGN_FLAG
FROM {{source('utils','fact_rent_journal_2020')}} j
where ( j.accounting_period_full_name like '%FY 2020%' OR j.accounting_period_full_name like '%Dec 2019%')
),

final_rents as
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
,CASE WHEN r.bill_period = 'Dec 2019' THEN j.actual_amount
      ELSE r.actual_amount END as actual_amount
,CASE WHEN r.bill_period = 'Dec 2019' THEN j.actual_amount_local
      ELSE r.actual_amount_local END as actual_amount_local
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
-- This is to handle 2020 Journal entry
--,CASE WHEN (r.bill_period like '%2020' or r.bill_period = 'Dec 2019')
,CASE WHEN r.bill_period in ('Dec 2019','Jan 2020','Feb 2020','Mar 2020','Apr 2020','May 2020','Jun 2020','Jul 2020','Aug 2020','Sep 2020','Oct 2020','Nov 2020')
      THEN COALESCE(COALESCE(j.acc_expense_recognition_date,r.new_expense_recognition_date),r.bill_date) 
      ELSE COALESCE(r.new_expense_recognition_date,r.bill_date)
      END AS expense_recognition_date
,monthname(expense_recognition_date)||' '||year(expense_recognition_date) as expense_recognition_period
--,CASE WHEN (r.bill_period like '%2020' or r.bill_period = 'Dec 2019')
 ,CASE WHEN r.bill_period in ('Dec 2019','Jan 2020','Feb 2020','Mar 2020','Apr 2020','May 2020','Jun 2020','Jul 2020','Aug 2020','Sep 2020','Oct 2020','Nov 2020')
      THEN COALESCE(j.cash_effect,'Non-Cash') 
      ELSE COALESCE(r.cash_effect,'Non-Cash') 
      END AS cash_effect
,r.due_date
,r.date_synced 
FROM journal_entry r
LEFT JOIN accounting_cash_effect j ON J.document_number = r.document_number 
          AND j.internal_ref = r.internal_ref
          and r.SIGN_FLAG  = j.SIGN_FLAG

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

),

--next two CTEs to get the rent ratio for unit level from building
total_bedcount as 
(
 SELECT d.building_id
 ,sum(CASE WHEN d.bedroom_count = 0 THEN 1 ELSE d.bedroom_count END) as total_bedroom_count
  from {{ref('dim_unit')}} d
  WHERE d.building_ref <> d.internal_ref 
  group by 1
),
rent_ratio as
(

SELECT  d.building_id as netsuite_building_id
  ,to_varchar(d.building_ref) as BUILDING_REF
  ,d.id as sonder_unit_id
  ,d.internal_ref
  ,e.entity_id as netsuite_unit_id
  ,CASE WHEN d.bedroom_count = 0 THEN 1 ELSE d.bedroom_count END AS bedroom_count_new
  ,bedroom_count_new/total_bedroom_count as rent_ratio 
  FROM {{ref('dim_unit')}} d
  LEFT JOIN {{source('netsuite','entity')}} e ON e.sonder_unit_id = to_varchar(d.id)
  LEFT JOIN total_bedcount t ON t.building_id = d.building_id
WHERE d.building_ref in (
      SELECT DISTINCT regexp_replace(internal_Ref, ' - BLDG','') from final_rents where unit_type = 'Building')
AND  d.internal_ref not in (
      SELECT DISTINCT regexp_replace(internal_Ref, ' - BLDG','') from final_rents where unit_type = 'Building')
)

SELECT DISTINCT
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
,r.currency
,r.payment_cycle_name
,r.document_number
,r.transaction_id
,r.transaction_line_id
,r.bill_date
,r.bill_period
,r.expense_recognition_date
,r.expense_recognition_period
,r.actual_amount
,r.actual_amount_local
,r.contract_start_date
,r.contract_end_date
,r.payment_structure_id
,r.payment_structure_start_date
,r.payment_structure_end_date
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.is_reversal
,r.memo
,r.description
,r.cash_effect
,r.due_date
,r.date_synced 
from final_rents r WHERE r.unit_type <> 'Building' 

UNION ALL

select DISTINCT COALESCE(rr.netsuite_unit_id,r.netsuite_unit_id) as netsuite_unit_id
,COALESCE(to_varchar(rr.sonder_unit_id),r.sonder_unit_id) as sonder_unit_id
,COALESCE(rr.internal_Ref,r.internal_Ref) as internal_Ref
,COALESCE(rr.netsuite_building_id,r.netsuite_building_id) as netsuite_building_id
,r.sonder_building_id
,r.building_ref
,r.floor
,r.city
,r.location_name
,r.account_number
,r.account_description
,r.currency
,r.payment_cycle_name
,r.document_number
,r.transaction_id
,r.transaction_line_id
,r.bill_date
,r.bill_period
,r.expense_recognition_date
,r.expense_recognition_period
,CASE WHEN r.actual_amount = 0 THEN 0
    ELSE r.actual_amount*COALESCE(rr.rent_ratio,1) END AS actual_amount
,CASE WHEN r.actual_amount_local = 0 THEN 0
    ELSE r.actual_amount_local*COALESCE(rr.rent_ratio,1)END AS actual_amount_local
,r.contract_start_date
,r.contract_end_date
,r.payment_structure_id
,r.payment_structure_start_date
,r.payment_structure_end_date
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.is_reversal
,r.memo
,r.description
,r.cash_effect
,r.due_date
,r.date_synced 
from final_rents r
  left join rent_ratio rr ON to_varchar(regexp_replace(r.internal_Ref, ' - BLDG',''))  = to_varchar(rr.building_ref) OR to_varchar(r.building_ref) = to_varchar(rr.building_ref)
 WHERE r.unit_type = 'Building'
 




