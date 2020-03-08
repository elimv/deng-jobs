WITH FINANCIALS AS (

      SELECT DISTINCT--LET
      concat(coalesce(date, 'null'), coalesce(tx_type, 'null'), coalesce(inquiry_id, flex_lease_id, let_entries.unit_id,0), coalesce(category, 'null'), coalesce(subcategory, 'null'), coalesce(title, 'null'), coalesce(lac, false), coalesce(amount_type, 'null'), coalesce(asset_type,'null')) as primary_key
      , date
      , tx_type
      , let_entries.unit_id
      , inquiry_id
      , category
      , subcategory
      , title
      , COALESCE(amount,0) - COALESCE(cleaning_fee,0) as amount
      , amount_type
      , lac
      , currency
      , asset_type
      , flex_lease_id
      , max(let_entries.updated_at) as updated_at
      FROM {{ source('flatbook', 'let_entries') }} 
        LEFT JOIN (SELECT id, type, state FROM  {{ source('flatbook', 'inquiries') }})  i on i.id = inquiry_id
        LEFT JOIN {{ source('flatbook', 'daily_booking_revenues') }} cr on
          cr.booking_id = let_entries.inquiry_id
          AND cr.booking_revenue_date = let_entries.date
          AND (let_entries.tx_type = 'Revenue' and let_entries.category = 'booking' and revenue_taxes_excluded = let_entries.amount)
      WHERE COALESCE(amount_type,'') <> 'forecast'
        AND COALESCE(i.type,'') not in ('EmployeeInquiry','PartnerInquiry')
        AND subcategory not in ('rent')
        AND coalesce(i.state,'') <> 'dead'        
        GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14


  UNION ALL

      SELECT --LET
      concat(coalesce(date, 'null'), coalesce(tx_type, 'null'), coalesce(inquiry_id,let_entries.unit_id,0), coalesce(category,'null'), coalesce(subcategory,'null'), coalesce(lac, false), coalesce(amount_type, 'null'), coalesce(asset_type,'null')) as primary_key
      , date
      , tx_type
      , let_entries.unit_id
      , inquiry_id
      , CASE
          WHEN LAC = FALSE THEN category
          WHEN LAC = TRUE THEN 'onboarding'
          END as category
      , subcategory
      , CASE
          WHEN LAC = FALSE THEN 'rent - cogs'
          WHEN LAC = TRUE THEN 'rent - lac'
          END as category
      , SUM(amount) AS amount
      , lower(amount_type) as amount_type
      , lac
      , currency
      , asset_type
      , flex_lease_id
      ,max(let_entries.updated_at) as updated_at
      FROM {{ source('flatbook', 'let_entries') }}
        LEFT JOIN (SELECT id, type, state FROM {{ source('flatbook', 'inquiries' ) }}) i on i.id = inquiry_id
      WHERE COALESCE(amount_type,'') <> 'forecast'
        AND COALESCE(i.type,'') not in ('EmployeeInquiry','PartnerInquiry')
        AND subcategory in ('rent')
        AND coalesce(i.state,'') <> 'dead'        
        GROUP BY 1,2,3,4,5,6,7,8,10,11,12,13,14

    UNION ALL

      SELECT --CANCELLATION REVENUE
      concat(COALESCE(fr.authorized_at::date,cancellation_date.max_date), 'Revenue', coalesce(fc.inquiry_id,unit_id,0), 'short term', 'cancellation revenue', 'cancellation revenue', 'Actual', FALSE) as primary_key
      , COALESCE(fr.authorized_at::date,cancellation_date.max_date) AS cancellation_date
      , 'Revenue'
      , unit_id
      , fc.inquiry_id
      , 'short term'
      , 'cancellation revenue'
      , 'cancellation revenue'
      , COALESCE(SUM(fc.amount),0) - COALESCE(SUM(fr.amount),0) as cancellation_revenue
      , 'Actual'
      , FALSE
      , i.quote_currency
      , null
      , null
      , max(fc.updated_at) as updated_at
      FROM {{ source('flatbook', 'flatbook_charges') }} fc
        LEFT JOIN {{ source('flatbook', 'flatbook_refunds') }} fr on fr.flatbook_charge_id = fc.id
        LEFT JOIN {{ source('flatbook', 'inquiries') }} i on i.id = fc.inquiry_id
        LEFT JOIN {{ source('flatbook', 'units') }} u on u.id = i.unit_id
        LEFT JOIN {{ source('flatbook', 'sources') }} on sources.id = u.source_id
        LEFT JOIN {{ source('flatbook', 'cities') }} on cities.id = u.city_id
        LEFT JOIN {{ source('flatbook', 'rental_sites') }} rs on rs.id = i.rental_site_id
        LEFT JOIN (
          SELECT
          auditable_id as inquiry_id
          , max(audits.created_at)::date as max_date
          FROM {{ source('flatbook', 'audits') }}
          LEFT JOIN {{ source('flatbook', 'inquiries') }} i on i.id = audits.auditable_id
          WHERE auditable_type = 'Inquiry'
          AND i.state = 'dead'
          GROUP BY 1) cancellation_date on cancellation_date.inquiry_id = fc.inquiry_id
        WHERE (i.state = 'dead')
          AND fc.paid = TRUE
          AND fc.name not in ('Tax Fee')
          GROUP BY 1,2,4,5,12

    UNION ALL

        SELECT
        concat(coalesce(dbr.booking_revenue_date,'null'), 'Revenue', coalesce(dbr.booking_id,dbr.unit_id,0), 'cleaning revenue', 'cleaning revenue', 'cleaning revenue', 'Actual', FALSE) as primary_key
        , dbr.booking_revenue_date
        , 'Revenue'::text
        , dbr.unit_id
        , dbr.booking_id
        , 'cleaning revenue'::text
        , 'cleaning revenue'::text
        , 'cleaning revenue'::text
        , dbr.cleaning_fee
        , 'Actual'::text
        , FALSE
        , i.quote_currency
        , null::text
        , null::bigint
        , max(dbr.updated_at)
      FROM {{ source('flatbook', 'daily_booking_revenues') }} dbr
        LEFT JOIN {{ source('flatbook', 'inquiries') }} i on i.id = dbr.booking_id
        WHERE COALESCE(i.type,'') not in ('EmployeeInquiry','PartnerInquiry')
        AND coalesce(i.state,'') <> 'dead'        
        GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14

  )

  SELECT DISTINCT
      f.primary_key
    , f.date
    , f.unit_id
    , f.tx_type
    , f.category
    , f.subcategory
    , f.title
    , f.amount as amount_native
    , COALESCE(f.currency,i.final_currency) as currency
    , COALESCE(f.amount_type,'n/a') as amount_type
    , f.inquiry_id as inquiry_id
    , 'booking' as inquiry_type
    , COALESCE(f.lac,FALSE) as is_lac
    , f.asset_type
    , f.updated_at
  FROM financials f
    JOIN  prod_repl.flatbook.inquiries i on f.inquiry_id = i.id and f.unit_id = i.unit_id
    WHERE f.inquiry_id is not null    

  UNION ALL

     SELECT DISTINCT
      f.primary_key
    , f.date
    , f.unit_id
    , f.tx_type
    , f.category
    , f.subcategory
    , f.title
    , f.amount as amount_native
    , COALESCE(f.currency,u.currency) as currency
    , COALESCE(f.amount_type,'n/a') as amount_type
    , f.flex_lease_id as inquiry_id
    , 'guest lease'as inquiry_type
    , COALESCE(f.lac,FALSE) as is_lac
    , f.asset_type
    , f.updated_at
  FROM financials f
    LEFT JOIN prod_repl.flatbook.units u on u.id = f.unit_id
    WHERE f.inquiry_id is null
