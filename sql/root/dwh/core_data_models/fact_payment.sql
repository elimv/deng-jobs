{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH payments as (
SELECT
    PI.id as payment_type_id,
    PT.payment_type,
    case when lower(PT.payment_type) like '%credit%' then 'credit' else 'cash' end as payment_type_derived,
    PI.payment_id,
    PI.invoice_id,
    PI.amount as amount_local,
    PI.currency as currency_code,
    PI.status as payment_status,
    RI.subject_id as inquiry_id,
    PI.created_at,
    PI.updated_at
FROM {{source('flatbook_public','revenue_receivable_invoices')}} RI
LEFT JOIN {{source('flatbook_public', 'revenue_payment_invoices')}} PI ON RI.ID = PI.invoice_id
LEFT JOIN {{source('flatbook_public', 'revenue_payments')}} P ON PI.payment_id = P.ID
LEFT JOIN {{source('flatbook_public', 'revenue_payment_types')}} PT ON p.payment_type_id = PT.ID
WHERE RI._fivetran_deleted = FALSE
    and PI._fivetran_deleted = FALSE
    and P._fivetran_deleted = FALSE
    and PT._fivetran_deleted = FALSE
    and PI.invoice_type = 'Revenue::ReceivableInvoice'
),

dead_inquiry as (
SELECT
    auditable_id as inquiry_id,
    max(audits.created_at) as cancelled_date
FROM {{ source('flatbook', 'audits') }}
JOIN  {{source('flatbook', 'inquiries')}} i ON i.id = audits.auditable_id
WHERE auditable_type = 'Inquiry'
    and i.state = 'dead'
    and audits.audited_changes like '%%state%%'
    and audits.audited_changes like '%%dead%%'
GROUP BY 1
),

currency as (
SELECT
    date
    ,currency_code
    ,us_exchange_rate
FROM {{ref('dim_currency')}}

UNION

SELECT
    dcp.date
    ,dcp.currency_code
    ,dcp.rolling_average_rate as us_exchange_rate
FROM {{ref('dim_currency_planning')}} dcp
LEFT JOIN {{ref('dim_currency')}} dc ON dcp.date=dc.date and dcp.currency_code=dc.currency_code
WHERE dc.date is null
)

SELECT
    p.payment_type_id,
    p.payment_type,
    p.payment_type_derived,
    p.payment_id,
    p.invoice_id,
    p.amount_local,
    p.currency_code,
    p.amount_local * coalesce(c.us_exchange_rate,1) as amount_usd,
    p.inquiry_id,
    fi.table_source,
    p.payment_status,
    p.created_at,
    p.updated_at
FROM payments p
LEFT JOIN currency c ON to_date(p.updated_at::date) = to_date(c.date::date) and p.currency_code = c.currency_code
LEFT JOIN {{ref('fact_inquiry_stage')}} fi ON p.inquiry_id = fi.inquiry_id
WHERE table_source is not null
