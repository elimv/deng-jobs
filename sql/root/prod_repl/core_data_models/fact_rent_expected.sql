
{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


with
--CTE to get account period details
account_period AS 
(
 SELECT DISTINCT acp.accounting_period_id
 ,acp.starting
 ,acp.ending
 ,acp.name  
 FROM {{ref('dim_accounting_periods_stage')}} acp
),

--CTE to get exchange rate to get USD exchange rate
exchange_rate AS
(
 SELECT cr.base_currency_id
  ,cr.date_effective
  ,AVG(cr.exchange_rate) as exchange_rate
  FROM {{source('netsuite','currencyrates')}} cr
    WHERE cr.currency_id = 1 
    AND cr._fivetran_deleted = FALSE
  group by 1,2
),

--CTE to get exchange rate to get USD exchange rate
exchange_rate_last AS
(
 SELECT distinct cr.base_currency_id
  ,last_value(cr.exchange_rate ignore NULLS) over (partition by cr.base_currency_id order by cr.date_effective) as exchange_rate
  FROM exchange_rate cr
),
--this cte is used to get right internal_ref based on historical change
entity_change AS
(
SELECT DISTINCT to_date(sn.date_created) as entity_create_date
                ,sn.company_id
                ,sn.standard_field
                ,sn.value_new
                ,sn.value_old,to_date(sn._fivetran_synced) as entity_change_date
  FROM {{source('netsuite','system_notes')}} sn JOIN {{source('netsuite','customers')}} c ON sn.value_new = c.full_name
        WHERE sn.name LIKE '%CHANGE Name/ID%'
),
--CTE to get all payment structure from PAM
fact_rent_pam as 
(
 SELECT f.PAYMENT_STRUCTURE_ID
 ,f.UNIT_ID
 ,f.CONTRACT_ID
 ,to_date(f.PAYMENT_START_DATE) as PAYMENT_START_DATE
 ,to_date(f.PAYMENT_END_DATE) as PAYMENT_END_DATE
 ,f.monthly_amount
  FROM {{ref('fact_rent')}} f
),
--CTE to get NETSUITE unit id for sonder id from PAM to join based on unit id with Netsuite payment structure
netsuite_pam_unit as
(
 SELECT e.entity_id as netsuite_unit_id
 ,f.payment_structure_id
 ,f.UNIT_ID as pam_unit_id
 ,f.CONTRACT_ID
 ,f.PAYMENT_START_DATE
 ,f.PAYMENT_END_DATE
 ,f.monthly_amount
 FROM {{source('netsuite','entity')}} e
 JOIN fact_rent_pam f
 ON e.sonder_unit_id = to_varchar(f.unit_id)
 WHERE e._fivetran_deleted = FALSE
),

-- CTEs to get avoid any payment structure overlap in NetSuite
payment_structure_a AS 
( 
 SELECT uca.unit_id AS unit 
  ,uca.unit_contract_assignment_id
 ,ups.payment_structure_start_date 
 ,ups.payment_structure_end_date
 ,ups.unit_payment_structure_id   
  FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
      JOIN   {{source('netsuite','unit_payment_structure')}} UPS 
      ON     uca.unit_contract_assignment_id = ups.unit_contract_assignment_id 
      and  UPS.PAYMENT_STRUCTURE_END_DATE <= UCA.contract_end_Date
), 
payment_structure_b AS 
( 
 SELECT uca.unit_id AS unit 
  ,uca.unit_contract_assignment_id
 ,ups.payment_structure_start_date 
 ,ups.payment_structure_end_date
 ,ups.unit_payment_structure_id  
  FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
      JOIN   {{source('netsuite','unit_payment_structure')}} UPS 
      ON     uca.unit_contract_assignment_id = ups.unit_contract_assignment_id 
      and  UPS.PAYMENT_STRUCTURE_END_DATE <= UCA.contract_end_Date
), 
payment_structure_c AS 
(
 SELECT b.unit_payment_structure_id 
 FROM   payment_structure_a a 
    JOIN   payment_structure_b b 
    ON     a.unit_contract_assignment_id = b.unit_contract_assignment_id 
    AND    (
    (b.payment_structure_start_date > a.payment_structure_start_date AND    b.payment_structure_start_date < a.payment_structure_end_date ) 
    OR  
    (b.payment_structure_start_date = a.payment_structure_start_date AND    b.payment_structure_end_date < a.payment_structure_end_date)
    OR 
    (b.payment_structure_start_date = a.payment_structure_start_date AND    b.payment_structure_end_date = a.payment_structure_end_date AND a.unit_payment_structure_id > b.unit_payment_structure_id))
),
-- CTEs to get avoid any payment structure overlap in NetSuite Ends here

-- CTE to get all payment structure details from NetSuite
payment_structure_row AS 
( 
 SELECT  ups.unit_payment_structure_id as payment_structure_id 
 ,uca.unit_contract_assignment_id as CONTRACT_ASSIGNMENT_ID
 ,uca.unit_id as netsuite_unit_id
 ,uca.contract_start_date AS contract_start_date
 ,uca.contract_end_date AS contract_end_date
 ,ups.payment_structure_start_date 
 ,ups.payment_structure_end_date 
 ,ups.payment_cycle_id 
 ,pc.payment_cycle_name AS payment_cycle_name
 ,ups.payment_currency_id
 ,ups.amount
 ,ups.amount / CASE WHEN PC.PAYMENT_CYCLE_NAME = 'Quarterly' THEN 3
               WHEN PC.PAYMENT_CYCLE_NAME = 'Semiannually' THEN 6
               WHEN PC.PAYMENT_CYCLE_NAME = 'Annually' THEN 12
               ELSE 1 END AS amount_monthly
  FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
      JOIN   {{source('netsuite','unit_payment_structure')}} UPS  
       ON       uca.unit_contract_assignment_id = ups.unit_contract_assignment_id
      JOIN  {{source('netsuite','payment_cycle')}} pc 
       ON ups.payment_cycle_id = pc.payment_cycle_id 
            WHERE ups.unit_payment_structure_id NOT IN (SELECT unit_payment_structure_id FROM payment_structure_c)
            AND ups._fivetran_deleted = FALSE
            and  UPS.PAYMENT_STRUCTURE_END_DATE <= UCA.contract_end_Date
       ORDER BY uca.unit_id, 
                ups.payment_structure_start_date
),

--CTE to smooth out the expected rent payment in NetSuite

netsuite_payment_structure as 
(
select pr.netsuite_unit_id
  ,pr.contract_assignment_id
  ,pr.contract_start_date
  ,pr.contract_end_date
  ,pr.payment_structure_id
  ,pr.payment_structure_start_date
  ,pr.payment_structure_end_date
  ,pr.payment_cycle_name
  ,pr.amount_monthly
  ,pr.payment_currency_id
  ,ap.accounting_period_id
  ,ap.name as payment_period
  ,CASE 
  WHEN date_part(MONTH,pr.payment_structure_start_date)||'-'||date_part(YEAR,pr.payment_structure_start_date) = date_part(MONTH,ap.starting)||'-'||date_part(YEAR,ap.starting)
        AND pr.payment_structure_start_date<>ap.starting
  THEN pr.payment_structure_start_date
  ELSE starting
  end as payment_period_start_date  
  ,CASE 
   WHEN date_part(MONTH,pr.payment_structure_end_date)||'-'||date_part(YEAR,pr.payment_structure_end_date) = date_part(MONTH,ap.ending)||'-'||date_part(YEAR,ap.ending)
        AND pr.payment_structure_end_date<>ap.ending
  THEN pr.payment_structure_end_date
  ELSE ending
  end as payment_period_end_date
,CASE WHEN date_part(MONTH,pr.payment_structure_start_date)||'-'||date_part(YEAR,pr.payment_structure_start_date) = date_part(MONTH,ap.starting)||'-'||date_part(YEAR,ap.starting)
        AND pr.payment_structure_start_date<>starting
   THEN ((DATEDIFF(day,pr.payment_structure_start_date,ending))+1)/date_part(day,ap.ending)
   WHEN date_part(MONTH,pr.payment_structure_end_date)||'-'||date_part(YEAR,pr.payment_structure_end_date) = date_part(MONTH,ap.ending)||'-'||date_part(YEAR,ap.ending)
        AND pr.payment_structure_end_date<>ending
   THEN ((DATEDIFF(day,ap.starting,pr.payment_structure_end_date))+1)/date_part(day,ap.ending)
   ELSE 1 END * pr.amount_monthly as expected_amount_local
FROM payment_structure_row pr LEFT JOIN account_period ap ON 
date_trunc('month',pr.payment_structure_start_date)<=ap.starting and LAST_DAY(pr.payment_structure_end_date)>=LAST_DAY(ap.ending)
),

--CTE to smooth out the expected rent payment in PAM

pam_payment_structure as
(
select pr.NETSUITE_UNIT_ID
  ,NULL as contract_assignment_id
  ,NULL as contract_start_date
  ,NULL as contract_end_date
  ,pr.payment_structure_id
  ,pr.payment_start_date as payment_structure_start_date
  ,pr.payment_end_date as payment_structure_end_date
  ,NULL as payment_cycle_name
  ,pr.MONTHLY_AMOUNT
  ,NULL as payment_currency_id
  ,ap.accounting_period_id
  ,ap.name as payment_period
    ,CASE 
  WHEN date_part(MONTH,pr.payment_start_date)||'-'||date_part(YEAR,pr.payment_start_date) = date_part(MONTH,ap.starting)||'-'||date_part(YEAR,ap.starting)
        AND pr.payment_start_date<>ap.starting
  THEN pr.payment_start_date
  ELSE ap.starting
  end as payment_period_start_date  
  ,CASE 
  WHEN date_part(MONTH,pr.payment_end_date)||'-'||date_part(YEAR,pr.payment_end_date) = date_part(MONTH,ap.ending)||'-'||date_part(YEAR,ap.ending)
        AND pr.payment_end_date<>ap.ending
  THEN pr.payment_end_date
  ELSE ap.ending
  end as payment_period_end_date
  ,CASE WHEN date_part(MONTH,pr.payment_start_date)||'-'||date_part(YEAR,pr.payment_start_date) = date_part(MONTH,ap.starting)||'-'||date_part(YEAR,ap.starting)
    AND pr.payment_start_date<>ap.starting
   THEN ((DATEDIFF(day,pr.payment_start_date,ap.ending))+1)/date_part(day,ap.ending)
   WHEN date_part(MONTH,pr.payment_end_date)||'-'||date_part(YEAR,pr.payment_end_date) = date_part(MONTH,ap.ending)||'-'||date_part(YEAR,ap.ending)
    AND pr.payment_end_date<>ap.ending
   THEN ((DATEDIFF(day,ap.starting,pr.payment_end_date))+1)/date_part(day,ap.ending)
   ELSE 1 END * pr.MONTHLY_AMOUNT as expected_amount_local
   FROM netsuite_pam_unit pr LEFT JOIN account_period ap ON 
    date_trunc('month',pr.payment_start_date)<=ap.starting and LAST_DAY(pr.payment_end_date)>=LAST_DAY(ap.ending)
),

--CTE to get final expected rent from NetSuite

netsuite_expected_rent as
(
SELECT n.netsuite_unit_id
  ,n.contract_assignment_id
  ,n.contract_start_date
  ,n.contract_end_date
  ,n.payment_structure_id
  ,n.payment_structure_start_date
  ,n.payment_structure_end_date
  ,n.payment_cycle_name
  ,n.accounting_period_id
  ,n.payment_period
  ,n.payment_period_start_date
  ,n.payment_period_end_date
  ,n.payment_currency_id
  ,sum(n.expected_amount_local) as expected_amount_local
  FROM netsuite_payment_structure n
  GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13
  ),

--CTE to get payment structure from PAM in case missing in NetSuite

pam_expected_rent as
(
 SELECT p.netsuite_unit_id
  ,p.contract_assignment_id
  ,p.contract_start_date
  ,p.contract_end_date
  ,p.payment_structure_id
  ,p.payment_structure_start_date
  ,p.payment_structure_end_date
  ,p.payment_cycle_name
  ,p.accounting_period_id
  ,p.payment_period
  ,p.payment_period_start_date
  ,p.payment_period_end_date
  ,p.payment_currency_id
  ,sum(p.expected_amount_local) as expected_amount_local
FROM pam_payment_structure p
     where not exists  (SELECT 1 from netsuite_expected_rent a
                        WHERE a.netsuite_unit_id = p.netsuite_unit_id
                        AND a.payment_period = p.payment_period)  
  GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13
),

--CTE to combine PAM and NetSuite Payment structure

payment_structure_all AS
(
SELECT * FROM netsuite_expected_rent
UNION ALL
SELECT * FROM pam_expected_rent
),

--CTE to fill missing dimensions

final_payment_structures as 
( 
SELECT a.netsuite_unit_id
  ,COALESCE(lag(a.contract_assignment_id) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date),lead(a.contract_assignment_id) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date)) as contract_assignment_id
  ,COALESCE(lag(a.contract_start_date) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date),lead(a.contract_start_date) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date)) as contract_start_date
  ,COALESCE(lag(a.contract_end_date) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date),lead(a.contract_end_date) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date)) as contract_end_date
  ,a.payment_structure_id
  ,a.payment_structure_start_date
  ,a.payment_structure_end_date
  ,a.payment_cycle_name
  ,a.accounting_period_id
  ,a.payment_period
  ,a.payment_period_start_date
  ,a.payment_period_end_date
  ,COALESCE(lag(a.payment_currency_id) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date),lead(a.payment_currency_id) IGNORE NULLS over (PARTITION BY a.netsuite_unit_id  ORDER BY a.payment_structure_start_date)) as payment_currency_id
  ,a.expected_amount_local
  FROM payment_structure_all a

)

 
SELECT f.netsuite_unit_id
,CASE WHEN ec.entity_change_date > payment_period_start_date
      THEN ec.value_old
      ELSE c.full_name END AS internal_ref
,CASE WHEN (upper(internal_ref) LIKE '%SNDROFF%')  THEN 'Office' 
      WHEN (upper(internal_ref) LIKE '%SNDRWH%')  THEN 'Warehouse' 
      WHEN (upper(internal_ref) LIKE '%BLDG%')  THEN 'Building'
      WHEN (upper(internal_ref) LIKE ANY ('%FLR%','%COMM%','%VALET%','NOL - ESPL427 - 100')) THEN 'Floor'  
      WHEN (internal_ref IS  NULL)  THEN 'NA' 
      ELSE 'Unit' END AS unit_type 
,CASE WHEN UPPER(unit_type) = 'UNIT' AND LOWER(internal_ref) not like '%flr%' THEN c.sonder_unit_id
      ELSE NULL END AS sonder_unit_id
,CASE when UPPER(unit_type) in ('BUILDING') AND LOWER(internal_ref) not like '%flr%' THEN c.sonder_unit_id
      ELSE NULL END AS sonder_building_id 
  ,f.contract_assignment_id
  ,f.contract_start_date
  ,f.contract_end_date
  ,f.payment_structure_id
  ,f.payment_structure_start_date
  ,f.payment_structure_end_date
  ,f.payment_cycle_name
  ,f.accounting_period_id as payment_period_id
  ,f.payment_period as payment_period_name
  ,f.payment_period_start_date
  ,f.payment_period_end_date
  ,cur.symbol as currency
  ,f.expected_amount_local/(CASE WHEN f.payment_currency_id = 1 THEN 1
      ELSE NVL(fx.exchange_rate,fxl.exchange_rate) END) as expected_amount
  ,f.expected_amount_local as expected_amount_local
  
from final_payment_structures f
LEFT JOIN {{source('netsuite','entity')}} c on f.netsuite_unit_id = c.ENTITY_ID
LEFT JOIN  entity_change ec ON c.full_name  = ec.value_new AND  ec.company_id = f.netsuite_unit_id 
LEFT JOIN exchange_rate fx
    ON f.payment_currency_id = fx.base_currency_id
    and f.payment_period_start_date = fx.date_effective
LEFT JOIN exchange_rate_last fxl 
    ON f.payment_currency_id = fxl.base_currency_id
LEFT JOIN  {{source('netsuite','currencies')}}  cur ON f.payment_currency_id = cur.currency_id 
