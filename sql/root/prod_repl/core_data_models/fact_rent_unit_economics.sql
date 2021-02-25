{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

-- Fix to add internal ref from dim_unit based on sonder unit_id


with 
--CTE to get rents from actuals for past dates
rent_actuals as
(
 SELECT r.netsuite_unit_id
,r.sonder_unit_id
,r.sonder_building_id
,r.internal_ref
,r.currency
,r.expense_recognition_period
,min(r.expense_recognition_date) as expense_recognition_date
,sum(r.actual_amount) as actual_amount
,sum(r.actual_amount_local) as actual_amount_local
,COALESCE(avg(r.expected_amount),0) as expected_amount
,COALESCE(avg(r.expected_amount_local),0) as expected_amount_local
  FROM {{ref('fact_rent_actuals')}} r
 /*   left join (select f.netsuite_unit_id,f.payment_period_name,sum(f.expected_amount) as expected_amount, sum(f.expected_amount_local) as expected_amount_local
                from {{ref('fact_rent_expected')}} f
                group by 1,2)  e on e.netsuite_unit_id = r.netsuite_unit_id and r.expense_recognition_period = e.payment_period_name*/
  where r.account_number in ('51010','14020','21306','21098')
  and r.unit_type in ('Unit','Building','Floor','NA')
  AND r.document_number NOT IN ( 'DXB - ALFA - BLDG_Y2Q1',
                  'DXB - ALFA - BLDG_Y2Q1_CR',
                    'DXB - ALFA - BLDG_Y2Q2',
                  'DXB - ALFA - BLDG_Y1Q3.2',
                  'DXB - ALFA - BLDG_Y1Q3' )
  and r.STATUS  IN ('Approved for Posting','Paid In Full','Undefined')
  and (UPPER(r.memo) not like '%TAX%' OR r.memo is NULL)
GROUP BY 1,2,3,4,5,6
  
),

--CTE to get rents from expected for future dates
rent_expected as
 ( SELECT r.netsuite_unit_id
,r.sonder_unit_id
,r.sonder_building_id
,r.internal_ref
,r.currency
,r.payment_period_name as expense_recognition_period
,min(r.payment_period_start_date) as expense_recognition_date
,0 as actual_amount
,0 as actual_amount_local
,sum(r.expected_amount) as expected_amount
,sum(r.expected_amount_local) as expected_amount_local
  from {{ref('fact_rent_expected')}} r
       where not exists  (SELECT 1 from rent_actuals a
                        WHERE a.netsuite_unit_id = r.netsuite_unit_id
                        AND a.expense_recognition_period = r.payment_period_name)  
       and r.payment_period_name is not NULL
       and r.unit_type in ('Unit','Building','Floor','NA')
 group by 1,2,3,4,5,6

),

--CTE to get the Journal Entry
journal_entry as
 ( SELECT r.netsuite_unit_id
,r.sonder_unit_id
,r.sonder_building_id
,r.internal_ref
,r.currency
,r.expense_recognition_period as expense_recognition_period
,min(r.expense_recognition_date) as expense_recognition_date
,sum(r.actual_amount) as actual_amount
,sum(r.actual_amount_local) as actual_amount_local
,0 as expected_amount
,0 as expected_amount_local
  from {{ref('fact_rent_actuals_je_deposit')}} r
       where  r.transaction_type IN ( 'Journal' )
        and r.account_number in ('14020','21306','21098')
        and r.unit_type in ('Unit','Building','Floor','NA')
        AND r.cash_effect = 'Cash'
        and r.document_number not in ('JOU16265')
        and r.STATUS  IN ('Approved for Posting','Paid In Full','Undefined')
 group by 1,2,3,4,5,6

),
final as 
(
select 
ra.netsuite_unit_id
,ra.sonder_unit_id
,ra.sonder_building_id
,ra.internal_ref
,ra.currency
,ra.expense_recognition_period
,ra.expense_recognition_date
,ra.actual_amount
,ra.actual_amount_local
,ra.expected_amount
,ra.expected_amount_local 
	FROM rent_actuals ra

UNION ALL

select re.netsuite_unit_id
,re.sonder_unit_id
,re.sonder_building_id
,re.internal_ref
,re.currency
,re.expense_recognition_period
,re.expense_recognition_date
,re.actual_amount
,re.actual_amount_local
,re.expected_amount
,re.expected_amount_local  
	FROM rent_expected re 


UNION ALL

select je.netsuite_unit_id
,je.sonder_unit_id
,je.sonder_building_id
,je.internal_ref
,je.currency
,je.expense_recognition_period
,je.expense_recognition_date
,je.actual_amount
,je.actual_amount_local
,je.expected_amount
,je.expected_amount_local  
  FROM journal_entry je 

)


SELECT 
r.netsuite_unit_id
,r.sonder_unit_id
,r.sonder_building_id
,r.internal_ref
,r.currency
,r.expense_recognition_period
,MIN(r.expense_recognition_date) expense_recognition_date
,SUM(r.actual_amount) as actual_amount
,SUM(r.actual_amount_local) as actual_amount_local
,SUM(r.expected_amount) as expected_amount
,SUM(r.expected_amount_local) as expected_amount_local
FROM final r 
GROUP BY 1,2,3,4,5,6
