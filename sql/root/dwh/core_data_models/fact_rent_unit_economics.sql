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
,COALESCE(avg(e.expected_amount),0) as expected_amount
,COALESCE(avg(e.expected_amount_local),0) as expected_amount_local
  FROM {{ref('fact_rent_actuals')}} r
    left join (select f.netsuite_unit_id,f.payment_period_name,sum(f.expected_amount) as expected_amount, sum(f.expected_amount_local) as expected_amount_local
                from {{ref('fact_rent_expected')}} f
                group by 1,2)  e on e.netsuite_unit_id = r.netsuite_unit_id and r.expense_recognition_period = e.payment_period_name
  where r.account_number in ('51010','14020')
  and r.unit_type in ('Unit','Building')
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
       and r.unit_type in ('Unit','Building')
 group by 1,2,3,4,5,6

)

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
