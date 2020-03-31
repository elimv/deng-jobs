WITH dead_dates AS (
    SELECT auditable_id, max(audits.created_at::date) as dead_date
    FROM {{ source('flatbook', 'audits') }}
    LEFT JOIN {{ source('flatbook', 'inquiries') }} i on i.id = audits.auditable_id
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
FROM {{ source('flatbook', 'inquiries') }} i
    LEFT JOIN dead_dates dd on dd.auditable_id = i.id
    LEFT JOIN {{ source('flatbook', 'rental_sites') }} rs on rs.id = i.rental_site_id
