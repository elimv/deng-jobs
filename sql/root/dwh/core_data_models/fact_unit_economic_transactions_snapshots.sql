  {{
    config(
        materialized='incremental'
    )
}}

  SELECT -- Historical Data from LET
     ueh.primary_key
    , ueh.date::timestamp_ntz as date
    , coalesce(d.date,ueh.date::timestamp_ntz) as date_stay
    , coalesce(uc.unit_id,ueh.unit_id) as unit_id
    , ueh.tx_type
    , 'booking' as category
    , ueh.subcategory
    , ueh.title
    , case when i.state = 'dead' and datediff('day',i.check_in_dt, i.check_out_dt) > 0 then ueh.amount_native/datediff('day',i.check_in_dt, i.check_out_dt)
           else ueh.amount_native end as amount_local
    , ueh.currency 
    , ueh.amount_type
    , ueh.inquiry_id
    , ueh.is_lac
    , ueh.asset_type
    , ueh.updated_at
    , case when i.state = 'dead' and datediff('day',i.check_in_dt, i.check_out_dt) > 0 then ueh.amount_usd/datediff('day',i.check_in_dt, i.check_out_dt)
           else ueh.amount_usd end as amount_usd
  ,CASE WHEN ueh.inquiry_type = 'booking' then 'inquiries'
        WHEN ueh.inquiry_type = 'guest lease' then 'lease_inquiries' end as table_source
        ,TRUE as let_data  
    ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date 
  FROM prod_repl.core_data_models.unit_economic_transactions_history_snapshot ueh
  LEFT JOIN {{ref('dim_unit_calendar_daily')}} uc on ueh.inquiry_id=uc.date_status_id and ueh.date=uc.date and uc.date_status<>'internal_hold'
  AND uc.table_source = 'inquiries'
  JOIN  {{ ref('fact_inquiry') }} i on ueh.inquiry_id = i.inquiry_id and i.table_source = CASE WHEN ueh.inquiry_type = 'booking' then 'inquiries'
                                                                                          WHEN ueh.inquiry_type = 'guest lease' then 'lease_inquiries' end
  LEFT JOIN dim_date d on d.date between i.check_in_dt and dateadd('day',-1,i.check_out_dt) and i.state = 'dead'
  LEFT JOIN (select inquiry_id, table_source from {{ref('fact_revenue_daily')}} where (item_type <> 'adjustment' and booked_at < '2019-11-01') or booked_at >= '2019-11-01' ) fb
  on ueh.inquiry_id = fb.inquiry_id  and fb.table_source = CASE WHEN ueh.inquiry_type = 'booking' then 'inquiries'
                                                                WHEN ueh.inquiry_type = 'guest lease' then 'lease_inquiries' end
  LEFT JOIN {{source('flatbook', 'lease_inquiries')}} li on li.id = ueh.inquiry_id and ueh.inquiry_type = 'guest lease'
  WHERE fb.inquiry_id is null and ueh.subcategory != 'Combined' and ueh.subcategory not ilike '%tax%'
  and (ueh.tx_type = 'Revenue' or (ueh.tx_type = 'Expense' and subcategory in ('channel commission', 'credit card fees')))
  and COALESCE(amount_type,'') <> 'forecast'
  and subcategory not in ('rent')
  and coalesce(li.link_to_documents,'') = ''
  and i.inquiry_type not in ('EmployeeInquiry', 'PartnerInquiry')
  and ((i.state <> 'dead' and ueh.date between i.check_in_dt and dateadd('day',-1,i.check_out_dt)) or i.state = 'dead')

  UNION ALL

  SELECT DISTINCT -- STR Data from Revenue Refactor
      f.primary_key
    , case when i.state = 'dead' then i.cancelled_date::timestamp_ntz
           else f.date::timestamp_ntz end as date
    , f.date::timestamp_ntz as date_stay
    , f.unit_id
    , case when f.item_type ilike 'channel%' then 'Expense'
           when f.item_type in ('Hospitality Discount','Member Discount') then 'Expense'
           else 'Revenue' end as tx_type
    , 'booking' as category
    , case when i.state = 'dead' then 'cancellation revenue'
           when i.state <> 'dead' and f.item_type = 'Cleaning Fee' then 'cleaning revenue'
           else f.item_type end as subcategory
    , f.item_type as title
    , f.daily_charge_local as amount_local
    , f.currency_code as currency
    , 'Actual' as amount_type
    , f.inquiry_id as inquiry_id
    , FALSE as is_lac
    , 'NA' as asset_type
    , f.updated_at::timestamp_ntz
    , f.daily_charge_usd as amount_usd
    , f.table_source
    , FALSE as let_data
    ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date 
  FROM {{ref('fact_revenue_daily')}} f
  LEFT JOIN {{ref('fact_inquiry')}} i ON f.inquiry_id = i.inquiry_id and i.table_source='inquiries'
  WHERE f.table_source = 'inquiries'  and f.item_type != 'Combined' and f.item_type not ilike '%tax%'
    and f.item_type not in ('VAT','GST','City','Exempt','County','State','HST','PST','Security Deposits','security deposit')
    and f.invoice_type not ilike 'tax%'
    and i.inquiry_type not in ('EmployeeInquiry', 'PartnerInquiry')

  -- LTR data from NetSuite 
  UNION ALL 

  SELECT DISTINCT 
      l.primary_key
    , case when i.state = 'dead' then i.cancelled_date::timestamp_ntz
           else l.date::timestamp_ntz end as date
    , l.date::timestamp_ntz as date_stay
    , l.unit_id
    , case when l.item_type ilike 'channel%' then 'Expense'
           when l.item_type in ('Hospitality Discount','Member Discount') then 'Expense'
           else 'Revenue' end as tx_type
    , 'booking' as category
    , case when i.state = 'dead' then 'cancellation revenue'
       when l.item_type ilike '%cleaning revenue%' then 'cleaning revenue'
       when l.item_type ilike '%base fee%' or l.item_type ilike '%base revenue%' then 'base fee'
      -- when l.item_type ilike '%tax%' then 'tax'
       else l.item_type end as subcategory
    , 'corporate' as title
    , l.daily_charge_local as amount_local
    , l.currency_code as currency 
    , 'Actual' as amount_type
    , l.inquiry_id
    , FALSE as is_lac
    , 'NA' as asset_type
    , l.updated_at
    , l.daily_charge_usd as amount_usd
    , l.table_source
    , FALSE as let_data
    ,to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date 
  FROM {{ref('fact_revenue_daily')}} l 
  LEFT JOIN {{ref('fact_inquiry')}} i ON l.inquiry_id = i.inquiry_id and i.table_source='lease_inquiries'
  WHERE l.table_source = 'lease_inquiries' and i.inquiry_type not in ('EmployeeInquiry', 'PartnerInquiry')
    and l.item_type != 'Combined' and l.item_type not ilike '%tax%'
    and l.item_type not in ('VAT','GST','City','Exempt','County','State','HST','PST','Security Deposits','security deposit')
    and l.invoice_type not ilike 'tax%'
    and i.inquiry_type not in ('EmployeeInquiry', 'PartnerInquiry')

