{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


with reco_period as 
(
SELECT DISTINCT tranid 
                ,transaction_id
                ,to_date(nvl(try_to_date(('01 '|| substr(split_part(tranid,'_',2),1,3) || ' ' || substr(split_part(tranid,'_',3),1,4)),'DD MON YYYY'),to_date(trandate))) as recognition_date
                ,monthname(recognition_date)||' '||year(recognition_date) as recognition_period
  
from {{source('netsuite','transactions')}} where 
transaction_type in ('Bill','Bill Credit','Journal','Deposit','Manual')
),
--This CTE is to get the accounting period from NetSuite
account_period AS 
(
 SELECT DISTINCT acp.accounting_period_id
 ,acp.starting
 ,acp.ending
 ,acp.name  
 FROM {{source('netsuite','accounting_periods')}} acp
    WHERE acp._fivetran_deleted = FALSE
    AND acp.quarter = 'No'
    AND acp.year_0 = 'No'
    AND acp.is_adjustment = 'No'
),
--this set of code is to get right payment structure details
payment_structure_a AS 
( 
       SELECT uca.unit_id AS unit, 
              uca.unit_contract_assignment_id,
              ups.payment_structure_start_date, 
              ups.payment_structure_end_date,
              ups.unit_payment_structure_id  
       FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
       JOIN   {{source('netsuite','unit_payment_structure')}} UPS 
       ON     uca.unit_contract_assignment_id = ups.unit_contract_assignment_id 
       WHERE UPS._fivetran_deleted = FALSE
), 
payment_structure_b AS 
( 
       SELECT uca.unit_id AS unit,
              uca.unit_contract_assignment_id, 
              ups.payment_structure_start_date, 
              ups.payment_structure_end_date,
              ups.unit_payment_structure_id 
       FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
       JOIN   {{source('netsuite','unit_payment_structure')}} UPS 
       ON     uca.unit_contract_assignment_id = ups.unit_contract_assignment_id 
       WHERE UPS._fivetran_deleted = FALSE
), 
payment_structure_c AS 
(
select b.unit_payment_structure_id 
FROM   payment_structure_a a 
JOIN   payment_structure_b b 
ON     a.unit_contract_assignment_id = b.unit_contract_assignment_id 
AND    (
(b.payment_structure_start_date > a.payment_structure_start_date AND    b.payment_structure_start_date < a.payment_structure_end_date ) 
OR  
(b.payment_structure_start_date = a.payment_structure_start_date AND    b.payment_structure_end_date < a.payment_structure_end_date)
OR 
(b.payment_structure_start_date = a.payment_structure_start_date AND    b.payment_structure_end_date = a.payment_structure_end_date and a.unit_payment_structure_id > b.unit_payment_structure_id))
),
payment_structure_row AS 
( 
         SELECT   ups.unit_payment_structure_id as payment_structure_id, 
                  uca.unit_contract_assignment_id as contract_assignment_id, 
                  uca.unit_id AS unit, 
                  uca.contract_start_date as contract_start_date,
                  uca.contract_end_date as contract_end_date,
                  ups.payment_structure_start_date, 
                  ups.payment_structure_end_date, 
                  ups.unit_payment_structure_number, 
                  ups.payment_cycle_id, 
                  ups.free_rent, 
                  row_number() OVER (partition BY uca.unit_id ORDER BY ups.payment_structure_start_date DESC) AS rn
        FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
        JOIN   {{source('netsuite','unit_payment_structure')}} UPS 
         ON       uca.unit_contract_assignment_id = ups.unit_contract_assignment_id
         WHERE ups.unit_payment_structure_id NOT IN (SELECT unit_payment_structure_id FROM payment_structure_c)
         AND  UPS._fivetran_deleted = FALSE
         ORDER BY uca.unit_id, 
                  ups.payment_structure_start_date
),
--payment structure logic section ends here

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
-- Historical change for entity CTE ends 
rent AS 
(
SELECT DISTINCT COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID)                AS unit_id 
                ,c.sonder_unit_id                                       as sonder_unit_id
                ,COALESCE(u.building_id,bu.id)                          AS building_id 
                ,u.floor_of_the_building                                AS floor
                ,c.building_code                                        AS building_ref
                ,TRIM(COALESCE(NULLIF(COALESCE(COALESCE(ct.name,l.city),split_part(l.full_name ,':',2)),''),l.full_name)) AS city
                ,l.full_name                                            AS location_name 
                ,ac.accountnumber                                       AS account_number 
                ,ac.full_name                                           AS account_description 
                ,to_date(ups.contract_start_date)                       AS contract_start_date
                ,to_date(ups.contract_end_date)                         AS contract_end_date
                ,ups.payment_structure_id                               AS payment_structure_id 
                ,to_date(ups.payment_structure_start_date)              AS payment_structure_start_date 
                ,to_date(ups.payment_structure_end_date)                AS payment_structure_end_date 
                ,pc.payment_cycle_name                                  AS payment_cycle_name 
                ,t.tranid                                               AS document_number 
                ,t.transaction_type                                     AS transaction_type 
                ,t.transaction_id                                       AS transaction_id 
                ,t.accounting_period_id                                 AS bill_period_id
                ,acp.NAME                                               AS bill_period 
                ,ecp.ACCOUNTING_PERIOD_ID                               AS expense_recognition_period_id
                ,COALESCE(rec.recognition_period,acp.NAME)              AS expense_recognition_period 
                ,to_date(t.trandate)                                    AS bill_date 
                ,to_date(t.create_date)                                 AS bill_payment_date 
                ,to_date(COALESCE(rec.recognition_date,t.trandate))     AS expense_recognition_date --Check 
                ,CASE WHEN ec.entity_change_date > expense_recognition_date
                      THEN ec.value_old
                      ELSE c.full_name END                              AS internal_ref 
                ,cur.symbol                            AS currency
                ,CASE WHEN UPPER(ac.cashflow_rate_type) = 'HISTORICAL' THEN cer.historical_rate
                    WHEN UPPER(ac.cashflow_rate_type) = 'AVERAGE' THEN cer.average_rate
                    WHEN UPPER(ac.cashflow_rate_type) = 'CURRENT' THEN cer.current_rate
                    ELSE 1
                    END AS fx_rate  
                ,tl.amount_foreign * COALESCE(fx_rate,1) AS actual_amount 
                 ,tl.amount_foreign AS actual_amount_local 
                 ,t.memo as memo 
                  ,tl.memo AS description
                  ,tl.transaction_line_id AS transaction_line_id
                  ,t.status  AS status
                  ,i.name AS rent_type
                  ,t.is_reversal
                  ,ctr.list_item_name AS contract_type
                  ,t.due_date          AS due_date 
                  ,tl._fivetran_synced AS date_synced 

FROM            {{source('netsuite','transactions')}} t 
LEFT JOIN       {{source('netsuite','transaction_lines')}} tl ON t.transaction_id = tl.transaction_id 
LEFT JOIN       {{source('netsuite','transaction_address')}} ta ON t.transaction_id = ta.transaction_id 
LEFT JOIN       {{source('netsuite','items')}} I on TL.ITEM_ID = I.ITEM_ID
LEFT JOIN       {{source('netsuite','accounts')}} ac ON tl.account_id = ac.account_id 
LEFT JOIN       {{source('netsuite','entity')}} c on COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID) = c.ENTITY_ID
LEFT JOIN       {{source('flatbook', 'units')}} u  ON c.sonder_unit_id = to_varchar(u.id)
--LEFT JOIN       {{source('flatbook', 'buildings')}} bu on bu.id = u.building_id
LEFT JOIN       {{source('flatbook', 'buildings')}} bu on c.sonder_unit_id  = bu.internal_ref
LEFT JOIN       {{source('flatbook', 'cities')}} ct on u.city_id = ct.id
LEFT JOIN       {{source('netsuite','locations')}} l ON COALESCE(COALESCE(tl.location_id,t.location_id),c.location_id) = l.location_id 
LEFT JOIN       {{source('netsuite','contract_type')}} ctr ON c.contract_type_id = ctr.list_id
LEFT JOIN       {{source('netsuite','accounting_periods')}} acp ON t.accounting_period_id = acp.accounting_period_id 
LEFT JOIN       reco_period rec ON rec.transaction_id = t.transaction_id 
LEFT JOIN       {{source('netsuite','currencies')}} cur ON t.currency_id = cur.currency_id 
LEFT JOIN       account_period ecp 
                        ON to_date(COALESCE(rec.recognition_date,t.trandate)) >= ecp.starting 
                        AND to_date(COALESCE(rec.recognition_date,t.trandate)) <=  ecp.ending
LEFT JOIN       payment_structure_row ups 
                    ON COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID) = ups.unit
                    and to_date(ups.payment_structure_start_date) <= to_date(COALESCE(rec.recognition_date,t.trandate)) and to_date(ups.payment_structure_end_date) >= to_date(COALESCE(rec.recognition_date,t.trandate)) 
LEFT JOIN       {{source('netsuite','payment_cycle')}} pc ON ups.payment_cycle_id = pc.payment_cycle_id 
LEFT JOIN       entity_change ec ON c.full_name  = ec.value_new AND  ec.company_id = COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID)
LEFT JOIN {{source('netsuite','consolidated_exchange_rates')}} cer ON acp.ACCOUNTING_PERIOD_ID = cer.ACCOUNTING_PERIOD_ID
                            AND tl.SUBSIDIARY_ID = cer.from_SUBSIDIARY_ID
LEFT JOIN {{source('netsuite','subsidiaries')}} subFrom ON cer.FROM_SUBSIDIARY_ID = subFrom.SUBSIDIARY_ID
LEFT JOIN {{source('netsuite','subsidiaries')}} subTo ON cer.To_SUBSIDIARY_ID = subTo.SUBSIDIARY_ID
WHERE           cer.FROM_SUBSIDIARY_ID <> cer.To_SUBSIDIARY_ID
AND             ac.accountnumber IN (51010,14020,76010,76005,71033,21306,21098)
AND             t.transaction_type IN ('Bill','Bill Credit','Manual','Deposit','Journal')
AND             t.tranid  NOT LIKE '%TAX'
AND             tl._fivetran_deleted=FALSE
AND             t._fivetran_deleted=FALSE
)

SELECT
r.unit_id as netsuite_unit_id
,r.internal_ref
,r.building_id as netsuite_building_id
,r.floor
,r.building_ref
,CASE
      WHEN r.city ilike '%(old)%' THEN replace(r.city, '(old) ', '')
      WHEN r.city = 'New York' THEN 'New York City'
      WHEN r.city = 'Washington' THEN 'Washington D.C.'
      WHEN (r.city = 'Hospitalité Montreal' or r.city = 'Hospitalite Montreal') Then 'Montreal'
      WHEN r.city ilike '%Hospitalité%' THEN replace(replace(r.city, 'Hospitalité ', ''), 'é', 'e')
      WHEN (r.city ilike '%Warehouse - ROM%' OR r.city ilike 'Italy' OR r.city ilike 'Roma' ) THEN 'Rome'
      WHEN r.city ilike '%Warehouse - MIA%' THEN 'Miami'
      WHEN r.city ilike '%Warehouse - DEN%' THEN 'Denver'
      WHEN r.city ilike '%Warehouse - SFO%' THEN 'San Francisco'
      WHEN r.city ilike '%Warehouse - DXB%' THEN 'Dubai'
      WHEN r.city ilike '%Dublin%' THEN 'Dublin'
      WHEN (r.city ilike '%Dubai%'  OR  r.city = 'UAE') THEN 'Dubai'
      WHEN r.city ilike '%Cambridge%' THEN 'Boston'
      WHEN r.city ilike '%Elmwood%' THEN 'New Orleans'
      WHEN r.city ilike '%Ontario%' THEN 'Toronto'
      WHEN r.city ilike '%portland%' THEN 'Portland'
      WHEN (r.city ilike '%Warehouse - MTL%' OR r.city ilike '%Warehouse : MTL%' )THEN 'San Francisco'
      WHEN ( r.city ilike '%MXC%' OR r.city ilike '%Mexico%' ) THEN 'Mexico City'
      ELSE r.city
END AS CITY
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
,r.transaction_type
,r.transaction_id
,r.bill_period_id
,r.bill_period
,r.expense_recognition_period_id
--This hardcoding is for Palm spring Unit rent, need to change once we have MEMO/Description fixed in NetSuite
,CASE WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 1
    THEN 'Sep 2021' 
   WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 2
    THEN 'Oct 2021'
   WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 3
    THEN 'Nov 2021'
   WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 4
    THEN 'Dec 2021'
   ELSE r.expense_recognition_period END AS expense_recognition_period
,r.bill_date
,CASE WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 1
    THEN '2021-09-01' 
   WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 2
    THEN '2021-10-01'
   WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 3
    THEN '2021-11-01'
   WHEN r.document_number = 'PSP - E - PALM333 - BLDG_PREPAID_RENT' and r.transaction_line_id = 4
    THEN '2021-12-01'
   ELSE r.expense_recognition_date END AS expense_recognition_date
,r.bill_payment_date
--This hardcoding is due to wrong currency for few DUBAI units, need to remove once fixed in NetSuite
,CASE WHEN (r.city ilike '%Dubai%'  OR  r.city = 'UAE' OR r.city ilike '%Warehouse - DXB%' OR r.city = 'Dubai' OR CITY = 'Dubai' OR building_ref = 'DXB - ALFA') AND r.currency = 'USD'
      THEN 'AED'
 ELSE r.currency END AS currency
--This hardcoding is due to wrong currency for few DUBAI units, need to remove once fixed in NetSuite
,CASE WHEN (r.city ilike '%Dubai%'  OR  r.city = 'UAE' OR r.city ilike '%Warehouse - DXB%' OR r.city = 'Dubai' OR CITY = 'Dubai' OR building_ref = 'DXB - ALFA') AND r.currency = 'USD'
      THEN r.actual_amount * .27
      WHEN r.location_name = 'USA : Dubai (TEMPORARY - US)'
      THEN r.actual_amount * .27
 ELSE r.actual_amount END AS actual_amount
,r.actual_amount_local
,CASE WHEN to_date(bill_date) < to_date(expense_recognition_date) THEN 'TRUE'
      ELSE 'FALSE' END AS IS_PREPAID
,r.memo 
,r.description
,r.transaction_line_id
,r.status
,r.rent_type
,r.contract_type
,r.is_reversal
,CASE WHEN (upper(r.document_number) LIKE '%\\_TERM%' escape '\\')  THEN 'Terminated' 
      WHEN (upper(r.internal_ref) LIKE '%SNDROFF%')  THEN 'Office' 
      WHEN (upper(r.internal_ref) LIKE '%SNDRWH%')  THEN 'Warehouse' 
      WHEN (upper(r.internal_ref) LIKE '%BLDG%')  THEN 'Building'
      WHEN (upper(r.internal_ref) LIKE ANY ('%FLR%','%COMM%','%VALET%','NOL - ESPL427 - 100')) THEN 'Floor'  
      WHEN (r.internal_ref IS  NULL)  THEN 'NA' 
      ELSE 'Unit' END AS unit_type
,CASE WHEN UPPER(unit_type) = 'UNIT' AND LOWER(internal_ref) not like '%flr%' THEN r.sonder_unit_id
     ELSE NULL END AS sonder_unit_id
,CASE when UPPER(unit_type) in ('BUILDING') AND LOWER(internal_ref) not like '%flr%' THEN r.sonder_unit_id
     ELSE NULL END AS sonder_building_id 
,r.due_date
,r.date_synced 
FROM RENT r 

