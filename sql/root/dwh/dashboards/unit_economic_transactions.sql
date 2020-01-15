{{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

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
      FROM {{ source('flatbook', 'let_entries') }}
        LEFT JOIN (SELECT id, type FROM  {{ source('flatbook', 'inquiries') }})  i on i.id = inquiry_id
        LEFT JOIN {{ source('flatbook', 'daily_booking_revenues') }} cr on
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
      FROM {{ source('flatbook', 'let_entries') }}
        LEFT JOIN (SELECT id, type FROM {{ source('flatbook', 'inquiries' ) }}) i on i.id = inquiry_id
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
      FROM {{ source('flatbook', 'daily_booking_revenues') }} dbr
        LEFT JOIN {{ source('flatbook', 'inquiries') }} i on i.id = dbr.booking_id
        WHERE COALESCE(i.type,'') not in ('EmployeeInquiry','PartnerInquiry')

  ),
ue_trx as (
  SELECT DISTINCT
      f.id
    , f.date
    , f.unit_id
    , f.tx_type
    , f.category
    , f.subcategory
    , f.title
    , sum(f.amount) as amount_native
    , COALESCE(f.currency,u.currency) as currency
    , COALESCE(f.amount_type,'n/a') as amount_type
    , COALESCE(f.inquiry_id,f.flex_lease_id) as inquiry_id
    , CASE
      WHEN f.inquiry_id IS NOT NULL THEN 'booking'
      WHEN f.flex_lease_id IS NOT NULL THEN 'guest lease'
      ELSE 'n/a' END as inquiry_type
    , COALESCE(f.lac,FALSE) as is_lac
    , f.asset_type
  FROM financials f
    LEFT JOIN  {{ source('flatbook', 'units') }} u on u.id = f.unit_id
    GROUP BY 1,2,3,4,5,6,7,9,10,11,12,13,14
)
  SELECT DISTINCT
  ue_trx.*
  , concat(ue_trx.id, ue_trx.date) as primary_key
  , round(ue_trx.amount_native*COALESCE(fx.us_exchange_rate,1),4)::real as amount_usd
  , coalesce(l.updated_at, ue_trx.date) as updated_at
  FROM ue_trx
  LEFT JOIN  {{ source('flatbook', 'let_entries') }} l on ue_trx.id = l.id 
  LEFT JOIN dwh.core_data_models.dim_currency fx on (case when ue_trx.date <= current_date
    then fx.currency_code = ue_trx.currency and ue_trx.date = fx.date
    else fx.currency_code = ue_trx.currency and current_date = fx.date end)

  {% if is_incremental() %}
  AND updated_at::timestamp_ntz > (select max(updated_at::timestamp_ntz) from {{ this }} ) 
{% endif %}
