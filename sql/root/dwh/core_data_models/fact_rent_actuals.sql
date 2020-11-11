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
--this set of code is to get right payment structure details
payment_structure_a AS 
( 
       SELECT uca.unit_id AS unit, 
              ups.payment_structure_start_date, 
              ups.payment_structure_end_date,
              ups.unit_payment_structure_id  
       FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
       JOIN   {{source('netsuite','unit_payment_structure')}} UPS 
       ON     uca.unit_contract_assignment_id = ups.unit_contract_assignment_id 
), 
payment_structure_b AS 
( 
       SELECT uca.unit_id AS unit, 
              ups.payment_structure_start_date, 
              ups.payment_structure_end_date,
              ups.unit_payment_structure_id 
       FROM   {{source('netsuite','unit_contract_assignment')}} UCA 
       JOIN   {{source('netsuite','unit_payment_structure')}} UPS 
       ON     uca.unit_contract_assignment_id = ups.unit_contract_assignment_id 
), 
payment_structure_c AS 
(
select b.unit_payment_structure_id 
FROM   payment_structure_a a 
JOIN   payment_structure_b b 
ON     a.unit = b.unit 
AND    (
(b.payment_structure_start_date > a.payment_structure_start_date AND    b.payment_structure_start_date < a.payment_structure_end_date ) 
OR  
(b.payment_structure_start_date = a.payment_structure_start_date AND    b.payment_structure_end_date < a.payment_structure_end_date)
OR 
(b.payment_structure_start_date = a.payment_structure_start_date AND    b.payment_structure_end_date = a.payment_structure_end_date and a.unit_payment_structure_id > b.unit_payment_structure_id))
),
payment_structure_row AS 
( 
         SELECT   ups.unit_payment_structure_id, 
                  uca.unit_contract_assignment_id, 
                  uca.unit_id AS unit, 
                  uca.contract_start_date as contract_start_date,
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
  FROM {{source('netsuite','system_notes')}} sn JOIN {{source('netsuite','CUSTOMERS')}} c ON sn.value_new = c.full_name
        WHERE sn.name LIKE '%CHANGE Name/ID%'
),
rent AS 
(
SELECT DISTINCT COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID)                AS unit_id 
                ,CASE WHEN ec.entity_change_date > to_date(t.trandate) 
                      THEN ec.value_old
                      ELSE c.full_name END                              AS internal_ref 
                ,u.building_id                                          AS buliding_id 
                ,u.floor_of_the_building                                AS floor
                ,c.building_code                                        AS building_ref
                ,TRIM(COALESCE(NULLIF(COALESCE(COALESCE(ct.name,l.city),split_part(l.full_name ,':',2)),''),l.full_name)) AS city
                ,l.full_name                                            AS location_name 
                ,ac.accountnumber                                       AS account_number 
                ,ac.full_name                                           AS account_description 
                ,to_char(ups.contract_start_date,'MM/DD/YYYY')          AS contract_start_date 
                ,ups.unit_payment_structure_id                          AS unit_payment_structure_id 
                ,to_char(ups.payment_structure_start_date,'MM/DD/YYYY') AS payment_structure_start_date 
                ,to_char(ups.payment_structure_end_date,'MM/DD/YYYY')   AS payment_structure_end_date 
                ,pc.payment_cycle_name                                  AS payment_cycle_name 
                ,t.tranid                                               AS document_number 
                ,t.transaction_type                                     AS transaction_type 
                ,t.transaction_id                                       AS transaction_id 
                ,acp.NAME                                               AS bill_period 
                ,COALESCE(rec.recognition_period,acp.NAME)              AS expense_recognition_period 
                ,to_char(t.trandate,'MM/DD/YYYY')                       AS bill_date 
                ,to_char(COALESCE(rec.recognition_date,t.trandate),'MM/DD/YYYY')  AS expense_recognition_date --Check 
                ,cur.symbol                            AS currency
                ,CASE WHEN UPPER(ac.cashflow_rate_type) = 'HISTORICAL' THEN cer.historical_rate
                    WHEN UPPER(ac.cashflow_rate_type) = 'AVERAGE' THEN cer.average_rate
                    WHEN UPPER(ac.cashflow_rate_type) = 'CURRENT' THEN cer.current_rate
                    ELSE 1
                    END AS fx_rate  
                ,tl.amount_foreign * COALESCE(fx_rate,1) AS actual_amount 
                --,tl.amount_foreign/COALESCE(fx.rate,1) AS actual_amount  
                ,actual_amount    / 
                                      CASE 
                                                      WHEN pc.payment_cycle_name = 'Quarterly' THEN 3
                                                      WHEN pc.payment_cycle_name = 'Semianually' THEN 6
                                                      WHEN pc.payment_cycle_name = 'Annually' THEN 12
                                                      ELSE 1 
                                      END               AS monthly_amount  
                 ,tl.amount_foreign AS actual_amount_local  
                 ,actual_amount_local / 
                                      CASE 
                                                      WHEN pc.payment_cycle_name = 'Quarterly' THEN 3
                                                      WHEN pc.payment_cycle_name = 'Semianually' THEN 6
                                                      WHEN pc.payment_cycle_name = 'Annually' THEN 12
                                                      ELSE 1 
                                      END AS monthly_amount_local 
                  ,tl.memo AS memo
                  ,tl.transaction_line_id AS transaction_line_id
                  ,t.status  AS status
                  ,i.name AS rent_type
                  ,ctr.list_item_name AS contract_type
                  ,t.due_date          AS due_date 
                  ,tl._fivetran_synced AS date_synced 
FROM            {{source('netsuite','transactions')}} t 
LEFT JOIN       {{source('netsuite','transaction_lines')}} tl ON t.transaction_id = tl.transaction_id 
LEFT JOIN       {{source('netsuite','transaction_address')}} ta ON t.transaction_id = ta.transaction_id 
LEFT JOIN       {{source('netsuite','items')}} I on TL.ITEM_ID = I.ITEM_ID
LEFT JOIN       {{source('netsuite','accounts')}} ac ON tl.account_id = ac.account_id 
--LEFT JOIN       {{source('netsuite','CUSTOMERS')}} c on COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID) = CUSTOMER_ID
LEFT JOIN       {{source('netsuite','entity')}} c on COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID) = c.ENTITY_ID
LEFT JOIN       {{source('flatbook', 'units')}} u  ON c.sonder_unit_id = to_varchar(u.id)
LEFT JOIN       {{source('flatbook', 'cities')}} ct on u.city_id = ct.id
LEFT JOIN       {{source('netsuite','locations')}} l ON COALESCE(COALESCE(tl.location_id,t.location_id),c.location_id) = l.location_id 
LEFT JOIN       {{source('netsuite','contract_type')}} ctr ON c.contract_type_id = ctr.list_id
LEFT JOIN       {{source('netsuite','accounting_periods')}} acp ON t.accounting_period_id = acp.accounting_period_id 
LEFT JOIN       {{source('netsuite','currencies')}} cur ON t.currency_id = cur.currency_id 
LEFT JOIN       payment_structure_row ups ON COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID) = ups.unit --and max(rn) = 1
                and payment_structure_start_date <= t.trandate and payment_structure_end_date > t.trandate
                    
LEFT JOIN       {{source('netsuite','payment_cycle')}} pc ON ups.payment_cycle_id = pc.payment_cycle_id 
LEFT JOIN       reco_period rec ON rec.transaction_id = t.transaction_id 
LEFT JOIN       entity_change ec ON c.full_name  = ec.value_new AND  ec.company_id = COALESCE(t.UNIT_BODY_ID,tl.UNIT_LINE_ID)
/*LEFT JOIN       {{source('dashboards','currency_exchange_monthly')}} fx ON fx.dt = date_trunc('month',t.trandate) 
                      AND             fx.base = cur.symbol 
                      AND             fx.target = 'USD' */
LEFT JOIN {{source('netsuite','CONSOLIDATED_EXCHANGE_RATES')}} cer ON acp.ACCOUNTING_PERIOD_ID = cer.ACCOUNTING_PERIOD_ID
                            AND tl.SUBSIDIARY_ID = cer.from_SUBSIDIARY_ID
LEFT JOIN {{source('netsuite','SUBSIDIARIES')}} subFrom ON cer.FROM_SUBSIDIARY_ID = subFrom.SUBSIDIARY_ID
LEFT JOIN {{source('netsuite','SUBSIDIARIES')}} subTo ON cer.To_SUBSIDIARY_ID = subTo.SUBSIDIARY_ID
WHERE           cer.FROM_SUBSIDIARY_ID <> cer.To_SUBSIDIARY_ID
AND             ac.accountnumber IN (51010,14020,76010,76005,71033)
AND             t.transaction_type IN ('Bill','Bill Credit','Manual','Deposit','Journal')
AND             t.tranid  NOT LIKE '%TAX'
AND             tl._fivetran_deleted=FALSE
AND             t._fivetran_deleted=FALSE
)

SELECT
r.unit_id
,r.internal_ref
,r.buliding_id
,r.floor
,r.building_ref
,CASE
      WHEN r.city ilike '%(old)%' THEN replace(r.city, '(old) ', '')
      WHEN r.city = 'New York' THEN 'New York City'
      WHEN r.city = 'Washington' THEN 'Washington D.C.'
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
      WHEN (r.city ilike '%Warehouse - MTL%' OR r.city ilike '%Warehouse : MTL%' )THEN 'San Francisco'
      WHEN ( r.city ilike '%MXC%' OR r.city ilike '%Mexico%' ) THEN 'Mexico City'
      ELSE r.city
END AS CITY
,r.location_name
,r.account_number
,r.account_description
,r.contract_start_date
,r.unit_payment_structure_id
,r.payment_structure_start_date
,r.payment_structure_end_date
,r.payment_cycle_name
,r.document_number
,r.transaction_type
,r.transaction_id
,r.bill_period
,r.expense_recognition_period
,r.bill_date
,r.expense_recognition_date
,r.currency
,r.actual_amount
,r.actual_amount_local
,CASE WHEN to_date(bill_date) < to_date(expense_recognition_date) THEN 'TRUE'
      ELSE 'FALSE' END AS IS_PREPAID
,r.memo
,r.transaction_line_id
,r.status
,r.rent_type
,r.contract_type
,CASE WHEN (upper(r.document_number) LIKE '%\\_TERM%' escape '\\')  THEN 'Terminated' 
      WHEN (upper(r.internal_ref) LIKE '%SNDROFF%')  THEN 'Office' 
      WHEN (upper(r.internal_ref) LIKE '%SNDRWH%')  THEN 'Warehouse' 
      WHEN (upper(r.internal_ref) LIKE '%BLDG%')  THEN 'Building' 
      ELSE 'Unit' END AS unit_type
,r.due_date
,r.date_synced 
FROM RENT r 

