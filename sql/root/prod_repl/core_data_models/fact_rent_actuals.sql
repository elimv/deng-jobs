{{
    config(
        materialized="table",
        schema = "staging"
    )
}}



with
--CTE to split accounting period into different monthly cycle for smooth out rent
accounting_period as 
(
SELECT  acp.accounting_period_id
  ,monthname(acp.starting)||' '||year(acp.starting) as Input_Period
  ,monthname(acp.starting)||' '||year(acp.starting) as New_Period
  ,0 as sq
  ,'Monthly' as Payment_Cycle
  ,acp.starting as starting
  ,acp.ending
  ,1 as PCT 
 FROM {{ref('dim_accounting_periods_stage')}} acp
  
UNION
  
SELECT  acp.accounting_period_id
 ,monthname(acp.starting)||' '||year(acp.starting) as Input_Period
 ,monthname(dateadd(month,r.sq,acp.starting))||' '||year(dateadd(month,r.sq,acp.starting)) as New_Period
 ,r.sq sq
 ,'Quarterly' as Payment_Cycle
 ,dateadd(month,r.sq,acp.starting) as starting
 ,LAST_DAY(dateadd(month,r.sq,acp.starting)) as ending
,to_decimal('1','99.99',9,2)/to_decimal('3','99.99',9,2) as PCT  
 FROM {{ref('dim_accounting_periods_stage')}} acp
 CROSS JOIN (select row_number() over (order by seq1()) -1 as sq from table(generator(rowcount=>3))) r
  
 UNION
  
 SELECT  acp.accounting_period_id
 ,monthname(acp.starting)||' '||year(acp.starting) as Input_Period
 ,monthname(dateadd(month,r.sq,acp.starting))||' '||year(dateadd(month,r.sq,acp.starting)) as New_Period
 ,r.sq sq
 ,'Semiannually' as Payment_Cycle
 ,dateadd(month,r.sq,acp.starting) as starting
 ,LAST_DAY(dateadd(month,r.sq,acp.starting)) as ending
 ,to_decimal('1','99.99',9,2)/to_decimal('6','99.99',9,2) as PCT
 FROM {{ref('dim_accounting_periods_stage')}} acp
 CROSS JOIN (select row_number() over (order by seq4())-1 as sq from table(generator(rowcount=>6))) r
  ),
  
--CTE to get expected rent for the unit
rent_expected AS
( 
 SELECT DISTINCT f.NETSUITE_UNIT_ID
 ,f.contract_assignment_id
 ,TO_DATE(f.CONTRACT_START_DATE) AS CONTRACT_START_DATE
 ,TO_DATE(f.CONTRACT_END_DATE) AS CONTRACT_END_DATE
 ,f.PAYMENT_PERIOD_ID
 ,f.payment_period_name
 ,f.CURRENCY
 ,MAX(f.payment_cycle_name) as payment_cycle_name 
 ,MIN(f.payment_period_start_date) as paymentperiod_start_date
 ,MAX(f.payment_period_end_date) as payment_period_end_date
 ,SUM(f.expected_amount) as expected_amount  --This will be issue for 4329
 ,SUM(f.expected_amount_local) as expected_amount_local
 FROM {{ref('fact_rent_expected')}} f  where contract_start_date is not null
   GROUP BY 1,2,3,4,5,6,7
   ORDER BY 1,4
),

--CTE to get gaap amount for the unit

gaap_amount_a AS
(
SELECT distinct r.NETSUITE_UNIT_ID
  ,MIN(r.CONTRACT_START_DATE) as CONTRACT_START_DATE
  ,MAX(r.CONTRACT_END_DATE) as CONTRACT_END_DATE
  ,SUM(r.expected_amount)  as expected_amount
 ,SUM(r.expected_amount_local)  as expected_amount_local
FROM rent_expected r
group by 1
),

gaap_amount AS
(
SELECT DISTINCT g.NETSUITE_UNIT_ID
,round((IFF(DAY(g.contract_end_date) >= DAY(g.contract_start_date), DATEDIFF('month', g.contract_start_date,  g.contract_end_date), DATEDIFF('month', g.contract_start_date,  g.contract_end_date) - 1)
                    +
 IFF(DAY(g.contract_end_date) >= DAY(g.contract_start_date), (GREATEST(DAY(g.contract_end_date), DAY(g.contract_start_date)) - LEAST(DAY(g.contract_end_date), day(g.contract_start_date))) / 31, 1 - - (GREATEST(DAY(g.contract_end_date), DAY(g.contract_start_date)) - LEAST(DAY(g.contract_end_date), DAY(g.contract_start_date))) / 31)),0) as contract_months
,SUM(g.expected_amount)/NVL(NULLIF(contract_months,0),1)  as gaap_amount
,SUM(g.expected_amount_local)/NVL(NULLIF(contract_months,0),1)   as gaap_amount_local
FROM gaap_amount_a g
group by 1,2
),                                                                                                                                            

--CTE to get actuals rent paid for transaction types "Bill and Bill Credit"
rent_actuals AS
(
 SELECT r.netsuite_unit_id
,r.sonder_unit_id
,r.internal_ref
,r.netsuite_building_id
,to_varchar(r.sonder_building_id) as sonder_building_id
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
,r.bill_period
,r.bill_date
,r.expense_recognition_period_id
,r.expense_recognition_period
,r.expense_recognition_date
,r.currency
,r.actual_amount
,r.actual_amount_local
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.memo
,r.description
,r.due_date
,r.date_synced 
FROM {{ref('fact_rent_actuals_stage')}}  r
--  FROM DWH.CDM_UE_SANDBOX.fact_rent_actuals_stage r
    WHERE transaction_type in ('Bill','Bill Credit')
    and r.is_reversal = 'No'
    AND r.TRANSACTION_LINE_ID != 0
),

--CTE to smooth out the rents
smoothed_rent as
(
    SELECT r.netsuite_unit_id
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
,r.bill_period
,r.bill_date
,r.expense_recognition_period_id
,r.expense_recognition_period
,r.expense_recognition_date
,r.currency
,r.actual_amount
,r.actual_amount_local
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.memo
,r.description
,r.due_date
,r.date_synced 
,a.new_period as new_expense_recognition_period
,a.starting as expense_period_start_date
,r.actual_amount*nvl(PCT,1) as new_actual_amount
,r.actual_amount_local*nvl(PCT,1) as new_actual_amount_local
 from rent_actuals r
  LEFT JOIN accounting_period a
   on to_varchar(r.expense_recognition_period)=to_varchar(a.Input_Period)
   and r.PAYMENT_CYCLE_NAME=a.payment_cycle
   where transaction_type = 'Bill'
   and r.actual_amount <> 0 --This is added to avoid smoothing rent with amount paid as 0, example unit id 4329 in 2019 

UNION ALL

    SELECT r.netsuite_unit_id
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
,r.bill_period
,r.bill_date
,r.expense_recognition_period_id
,r.expense_recognition_period
,r.expense_recognition_date
,r.currency
,r.actual_amount
,r.actual_amount_local
,r.transaction_type
,r.status
,r.rent_type
,r.contract_type
,r.unit_type
,r.is_prepaid
,r.memo
,r.description
,r.due_date
,r.date_synced 
,r.expense_recognition_period as new_expense_recognition_period
,r.expense_recognition_date as expense_period_start_date
,r.actual_amount as new_actual_amount
,r.actual_amount_local as new_actual_amount_local
 from rent_actuals r
   where transaction_type = 'Bill'
   and r.actual_amount = 0
),

--CTE to get actuals present in fact_rent_actuals for non monthly rent

final_actuals as
(
SELECT DISTINCT a.netsuite_unit_id
,a.sonder_unit_id
,a.internal_ref
,a.netsuite_building_id
,a.sonder_building_id
,a.building_ref
,a.floor
,a.city
,a.location_name
,a.account_number
,a.account_description
,COALESCE(a.contract_start_date,e.contract_start_date) as contract_start_date
,COALESCE(a.contract_end_date,e.contract_end_date) as contract_end_date
,a.payment_structure_id
,a.payment_structure_start_date
,a.payment_structure_end_date
,a.payment_cycle_name
,a.document_number
,a.transaction_id
,a.transaction_line_id
,a.bill_period
,a.bill_date
,COALESCE(a.new_expense_recognition_period,a.expense_recognition_period) as expense_recognition_period
,COALESCE(a.expense_period_start_date,a.expense_recognition_date) as expense_recognition_date
,COALESCE(a.currency,e.CURRENCY) as CURRENCY
,a.New_Actual_Amount as actual_amount
,a.New_Actual_Amount_local as actual_amount_local
,a.transaction_type
,a.status
,a.rent_type
,a.contract_type
,a.unit_type
,a.is_prepaid
,a.memo
,a.description
,a.due_date
,a.date_synced 
,e.expected_amount
,e.expected_amount_local
,g.gaap_amount
,g.gaap_amount_local 
   FROM smoothed_rent a
    LEFT JOIN rent_expected e 
     ON a.netsuite_unit_id = e.netsuite_unit_id
      AND a.expense_recognition_period_id = e.PAYMENT_PERIOD_ID  
    LEFT JOIN gaap_amount g
     ON a.netsuite_unit_id=g.netsuite_unit_id
),

bill_credits as
(
 SELECT DISTINCT a.netsuite_unit_id
,a.sonder_unit_id
,a.internal_ref
,a.netsuite_building_id
,a.sonder_building_id
,a.building_ref
,a.floor
,a.city
,a.location_name
,a.account_number
,a.account_description
,a.contract_start_date
,a.contract_end_date
,a.payment_structure_id
,a.payment_structure_start_date
,a.payment_structure_end_date
,a.payment_cycle_name
,a.document_number
,a.transaction_id
,a.transaction_line_id
,a.bill_period
,a.bill_date
,a.expense_recognition_period
,a.expense_recognition_date
,a.currency
,a.actual_amount
,a.actual_amount_local
,a.transaction_type
,a.status
,a.rent_type
,a.contract_type
,a.unit_type
,a.is_prepaid
,a.memo
,a.description
,a.due_date
,a.date_synced 
,0 as expected_amount
,0 as expected_amount_local
,0 as gaap_amount
,0 as gaap_amount_local

   FROM rent_actuals a
     WHERE a.transaction_type = 'Bill Credit'
),
final_rents as
(
select m.* 
  FROM final_actuals m 
UNION ALL 
select b.*
  from bill_credits b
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
  WHERE d.building_ref <> d.internal_ref

)


SELECT DISTINCT r.netsuite_unit_id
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
,r.bill_period
,r.bill_date
,r.expense_recognition_period
,r.expense_recognition_date
,r.actual_amount
,r.actual_amount_local
,r.expected_amount
,r.expected_amount_local
,r.gaap_amount
,r.gaap_amount_local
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
,r.memo
,r.description
,r.due_date
,r.date_synced 
 from final_rents r WHERE r.unit_type in ('Unit','Office','Warehouse')
 --Handle NULL SONDER UNIT ID in case of no NETSUITE UNIT ID passed only for Series F audit
 OR (r.unit_type = 'NA' AND not (r.document_number like any ('NOL - ESPL427%','AUS - WHIT2060 - BLDG%','ROM - MORO2%','HOU - WATE2801%','DUB - HANO6%','SFO - CHAN185 - BLDG%')))
 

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
,r.bill_period
,r.bill_date
,r.expense_recognition_period
,r.expense_recognition_date
,CASE WHEN r.actual_amount = 0 THEN 0
    ELSE r.actual_amount*COALESCE(rr.rent_ratio,1) END AS actual_amount
,CASE WHEN r.actual_amount_local = 0 THEN 0
    ELSE r.actual_amount_local*COALESCE(rr.rent_ratio,1)END AS actual_amount_local
,CASE WHEN r.expected_amount = 0 THEN 0
    ELSE r.expected_amount*COALESCE(rr.rent_ratio,1) END AS expected_amount
,CASE WHEN r.expected_amount_local = 0 THEN 0
    ELSE r.expected_amount_local*COALESCE(rr.rent_ratio,1) END AS expected_amount_local
,CASE WHEN r.gaap_amount = 0 THEN 0
    ELSE r.gaap_amount*COALESCE(rr.rent_ratio,1)  END AS gaap_amount
,CASE WHEN r.gaap_amount_local = 0 THEN 0 
    ELSE r.gaap_amount_local*COALESCE(rr.rent_ratio,1) END AS gaap_amount_local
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
,r.memo
,r.description
,r.due_date
,r.date_synced 
from final_rents r
 left join rent_ratio rr ON to_varchar(regexp_replace(r.internal_Ref, ' - BLDG',''))  = to_varchar(rr.building_ref) 
 --Handle NULL SONDER UNIT ID in case of no NETSUITE UNIT ID passed only for Series F audit
 OR (CASE WHEN to_varchar(r.building_ref) = 'SFO - FULL1000' then 'SFO - FULT1000' = to_varchar(rr.building_ref)
     WHEN (r.unit_type = 'NA'  AND r.document_number like 'AUS - WHIT2060 - BLDG%') then 'AUS - WHIT2060' = to_varchar(rr.building_ref)
     WHEN (r.unit_type = 'NA'  AND r.document_number like 'NOL - ESPL427%') then 'NOL - ESPL427' = to_varchar(rr.building_ref)
     WHEN (r.unit_type = 'NA'  AND r.document_number like 'ROM - MORO2%') then 'ROM - MORO2' = to_varchar(rr.building_ref)
     WHEN (r.unit_type = 'NA'  AND r.document_number like 'HOU - WATE2801%') then 'HOU - WATE2801' = to_varchar(rr.building_ref)
     WHEN (r.unit_type = 'NA'  AND r.document_number like 'DUB - HANO6%') then 'DUB - HANO6' = to_varchar(rr.building_ref)
     WHEN (r.unit_type = 'NA'  AND r.document_number like 'SFO - CHAN185 - BLDG%') then 'SFO - CHAN185' = to_varchar(rr.building_ref)
     else to_varchar(r.building_ref)  = to_varchar(rr.building_ref)
     END )
 WHERE r.unit_type in ('Building','Floor')
 OR (r.unit_type = 'NA' AND r.document_number like any ('NOL - ESPL427%','AUS - WHIT2060 - BLDG%','ROM - MORO2%','HOU - WATE2801%','DUB - HANO6%','SFO - CHAN185 - BLDG%'))
 