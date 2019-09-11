WITH dead_dates AS (
    SELECT auditable_id, max(audits.created_at::date) as dead_date
    FROM {{ source('prod_repl', 'audits') }}
    LEFT JOIN {{ source('prod_repl', 'inquiries') }} i on i.id = audits.auditable_id
    WHERE auditable_type = 'Inquiry'
        AND i.state = 'dead'
        AND audits.audited_changes LIKE '%%state%%'
        AND audits.audited_changes LIKE '%%dead%%'
    GROUP BY 1
)

SELECT
    i.id
    , status
    , state
    , i.unit_id
    , inquiry_dt
    , cast(booked_at as timestamp_ntz(9)) as booked_at
    , check_in_dt
    , check_out_dt
    , dd.dead_date as cancelled_date
    , rs.name as site
    , COALESCE(i.type,'GuestInquiry') inquiry_type
    , round(quote_price,2)::float as quote_price
    , quote_currency
    , offer_price
    , offer_currency
    , final_gross_price
    , final_net_price
    , cleaning_fee
    , final_currency
    , total_rev_usd
    , str_net_usd
    , str_cleaning_usd
    , str_cancelled_usd
    , channel_commission_usd
    , cc_fees_usd
FROM {{ source('prod_repl', 'inquiries') }} i
    LEFT JOIN dead_dates dd on dd.auditable_id = i.id
    LEFT JOIN {{ source('prod_repl', 'rental_sites') }} rs on rs.id = i.rental_site_id
    LEFT JOIN (
        SELECT
            date_status_id
            , SUM(total_rev) total_rev_usd
            , SUM(str_net) str_net_usd
            , SUM(str_cleaning) str_cleaning_usd
            , SUM(str_cancelled) str_cancelled_usd
            , SUM(channel_commission) channel_commission_usd
            , SUM(cc_fees) cc_fees_usd
            FROM {{ ref('daily_unit_economics') }}
            WHERE date_status in ('st_booked','Partner','Employee')
            GROUP BY 1
        ) daily_ue on daily_ue.date_status_id = i.id
