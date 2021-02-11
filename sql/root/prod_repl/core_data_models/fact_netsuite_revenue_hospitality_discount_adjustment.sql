{{config(materialized="table",schema = "staging")}}


select 
  t.transaction_id
  ,t.tranid as journal_id
  ,t.created_by_id
  ,t.je_name
  ,tl.memo
  ,tl.account_id
  ,a.full_name
  ,t.accounting_period_id
     ,t.memo as JE_Description
  ,t.status
  ,tl.amount * -1 as amount
  , split_part(tl.memo,'|',1) as inquiry_id
  ,case when t.memo ilike '%metabase%' then null else split_part(tl.memo,'|',3) end as tranid
  ,case when t.memo ilike '%metabase%' then split_part(tl.memo,'|',3) else split_part(tl.memo,'|',4) end as line_item_type
  ,case when t.memo ilike '%metabase%' then split_part(tl.memo,'|',4) else split_part(tl.memo,'|',5) end as internal_ref
  ,case when t.memo ilike '%metabase%' then split_part(tl.memo,'|',5) else split_part(tl.memo,'|',6) end as  month_date
  
  from {{source('netsuite','transactions')}} t
  join {{source('netsuite','transaction_lines')}} tl on t.transaction_id = tl.transaction_id
     left join {{source('netsuite','items')}} i on tl.item_id = i.item_id
     join {{source('netsuite','accounts')}} a on tl.account_id = a.account_id
  where  t.transaction_type ilike 'journal%'
  --and date_trunc('month', t.trandate) = '2020-08-01'
  --and t.accounting_period_id = 157
  and t.status = 'Approved for Posting'
  and (t.je_name ilike 'rv-dfr%' or t.je_name ilike 'rv-otr%')
  and try_to_number(split_part(tl.memo,'|',1)) is not null
And JE_Description like '%hospitality discount adjustment'

