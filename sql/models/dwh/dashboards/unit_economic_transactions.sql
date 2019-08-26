WITH FINANCIALS AS (

      SELECT --LET
      let_entries.id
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
      FROM {{ source('prod_repl', 'let_entries') }}
        LEFT JOIN (SELECT id, type FROM  {{ source('prod_repl', 'inquiries') }})  i on i.id = inquiry_id
        LEFT JOIN {{ source('prod_repl', 'daily_booking_revenues') }} cr on
          cr.booking_id = let_entries.inquiry_id
          AND cr.booking_revenue_date = let_entries.date
          AND (let_entries.tx_type = 'Revenue' and let_entries.category = 'booking' and revenue_taxes_excluded = let_entries.amount)
      WHERE COALESCE(amount_type,'') <> 'forecast'
        AND COALESCE(i.type,'') not in ('EmployeeInquiry','PartnerInquiry')
        AND subcategory not in ('rent')

  UNION ALL

      SELECT --LET
      min(let_entries.id) as id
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
      FROM {{ source('prod_repl', 'let_entries') }}
        LEFT JOIN (SELECT id, type FROM {{ source('prod_repl', 'inquiries' ) }}) i on i.id = inquiry_id
      WHERE COALESCE(amount_type,'') <> 'forecast'
        AND COALESCE(i.type,'') not in ('EmployeeInquiry','PartnerInquiry')
        AND subcategory in ('rent')
       GROUP BY 2,3,4,5,6,7,8,10,11,12,13,14

    UNION ALL

      SELECT --CANCELLATION REVENUE
      fc.inquiry_id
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
      FROM {{ source('prod_repl', 'flatbook_charges') }} fc
        LEFT JOIN {{ source('prod_repl', 'flatbook_refunds') }} fr on fr.flatbook_charge_id = fc.id
        LEFT JOIN {{ source('prod_repl', 'inquiries') }} i on i.id = fc.inquiry_id
        LEFT JOIN {{ source('prod_repl', 'units') }} u on u.id = i.unit_id
        LEFT JOIN {{ source('prod_repl', 'sources') }} on sources.id = u.source_id
        LEFT JOIN {{ source('prod_repl', 'cities') }} on cities.id = u.city_id
        LEFT JOIN {{ source('prod_repl', 'rental_sites') }} rs on rs.id = i.rental_site_id
        LEFT JOIN (
          SELECT
          auditable_id as inquiry_id
          , max(audits.created_at)::date as max_date
          FROM {{ source('prod_repl', 'audits') }}
          LEFT JOIN {{ source('prod_repl', 'inquiries') }} i on i.id = audits.auditable_id
          WHERE auditable_type = 'Inquiry'
          AND i.state = 'dead'
          GROUP BY 1) cancellation_date on cancellation_date.inquiry_id = fc.inquiry_id
        WHERE (i.state = 'dead')
          AND fc.paid = TRUE
          AND fc.name not in ('Tax Fee')
        GROUP BY 1,2,4,12

    UNION ALL

        SELECT
        dbr.id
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
      FROM {{ source('prod_repl', 'daily_booking_revenues') }} dbr
        LEFT JOIN {{ source('prod_repl', 'inquiries') }} i on i.id = dbr.booking_id
        WHERE COALESCE(i.type,'') not in ('EmployeeInquiry','PartnerInquiry')

  ),
ue_trx as (
  SELECT
      f.id
    , date
    , unit_id
    , tx_type
    , category
    , subcategory
    , title
    , amount as amount_native
    , COALESCE(f.currency,u.currency) as currency
    , COALESCE(amount_type,'n/a') as amount_type
    , COALESCE(inquiry_id,flex_lease_id) as inquiry_id
    , CASE
      WHEN inquiry_id IS NOT NULL THEN 'booking'
      WHEN flex_lease_id IS NOT NULL THEN 'guest lease'
      ELSE 'n/a' END as inquiry_type
    , COALESCE(lac,FALSE) as is_lac
    , asset_type
  FROM financials f
    LEFT JOIN  {{ source('prod_repl', 'units') }} u on u.id = f.unit_id
)
  SELECT
  ue_trx.*
  , round(ue_trx.amount_native*1.0/COALESCE(fx.rate,1)*1.0,4)::real as amount_usd
  FROM ue_trx
  LEFT JOIN {{ source('prod_repl_1', 'currency_exchange') }} fx on (case when ue_trx.date <= current_date
    then fx.base = ue_trx.currency and fx.target = 'USD' and ue_trx.date = fx.dt
    else fx.base = ue_trx.currency and fx.target = 'USD' and current_date = fx.dt end)
