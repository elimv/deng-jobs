{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


WITH accounting_period AS 
(
 SELECT DISTINCT acp.accounting_period_id
 ,acp.starting
 ,acp.ending
 ,acp.name as accounting_period
 FROM {{source('netsuite','accounting_periods')}} acp
    WHERE acp._fivetran_deleted = FALSE
    AND acp.quarter = 'No'
    AND acp.year_0 = 'No'
    AND acp.is_adjustment = 'No'
),
currency_exchange_rate AS
(
SELECT DISTINCT 
cer.average_rate
,cer.current_rate
,cer.from_subsidiary_id
,cer.accounting_period_id 
FROM {{source('netsuite','consolidated_exchange_rates')}} cer
WHERE cer.to_subsidiary_id = 1
)

SELECT 
  t.transaction_id
  ,t.tranid AS journal_id
  ,t.created_by_id
  ,t.je_name
  ,tl.memo
  ,tl.account_id
  ,a.full_name
  ,acp.accounting_period
  ,t.memo AS JE_Description
  ,t.status
  ,cur.symbol AS currency_code
  ,tl.amount_foreign * -1 AS amount_local
  ,(tl.amount_foreign * -1) * (COALESCE(cer.current_rate,1)) AS amount
  ,split_part(tl.memo,'|',1) AS inquiry_id
  ,CASE WHEN t.memo ilike '%metabase%' THEN NULL ELSE split_part(tl.memo,'|',3) END AS tranid
  ,CASE WHEN t.memo ilike '%metabase%' THEN split_part(tl.memo,'|',3) ELSE split_part(tl.memo,'|',4) END AS line_item_type
  ,CASE WHEN t.memo ilike '%metabase%' THEN split_part(tl.memo,'|',4) ELSE split_part(tl.memo,'|',5) END AS internal_ref
  ,CASE WHEN t.memo ilike '%metabase%' THEN split_part(tl.memo,'|',5) ELSE split_part(tl.memo,'|',6) END AS month_date
  
  FROM {{source('netsuite','transactions')}} t
  JOIN {{source('netsuite','transaction_lines')}} tl ON t.transaction_id = tl.transaction_id
  LEFT JOIN {{source('netsuite','items')}} i ON tl.item_id = i.item_id
  JOIN {{source('netsuite','accounts')}} a ON tl.account_id = a.account_id
  LEFT JOIN accounting_period acp ON acp.accounting_period_id = t.accounting_period_id
  LEFT JOIN {{source('netsuite','currencies')}} cur ON t.currency_id = cur.currency_id 
  JOIN currency_exchange_rate cer ON cer.accounting_period_id = acp.accounting_period_id
                                  AND tl.subsidiary_id = cer.from_subsidiary_id
  WHERE t.transaction_type ilike 'journal%'
  AND t.status = 'Approved for Posting'
  AND (t.je_name ilike 'rv-dfr%' OR t.je_name ilike 'rv-otr%')
  AND try_to_number(split_part(tl.memo,'|',1)) IS NOT NULL
  AND (LOWER(JE_Description) LIKE '%inquiry revenue recognition' OR LOWER(JE_Description) LIKE '%metabase revenue recognition')