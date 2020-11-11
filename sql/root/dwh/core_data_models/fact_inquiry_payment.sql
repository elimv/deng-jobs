{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH inquiry_facts as
(
SELECT
    fi.inquiry_id,
    fi.table_source,
    fi.inquiry_dt::date as inquiry_date,
    fi.unit_id,
    fi.city_id,
    fi.currency_code as currency,
    fi.booked_at::date as booked_date,
    fi.check_in_dt::date as checkin_date,
    fi.check_out_dt::date as checkout_date,
    fi.length_of_stay,
    fi.days_before_arrival,
    fi.payment_plan_present,
    p.parent_inquiry_id
FROM {{ref('fact_inquiry_stage')}} fi
JOIN {{ref('fact_inquiry_adjustment')}} p ON fi.inquiry_id = p.inquiry_id and fi.table_source = p.table_source
WHERE fi.booked_at is not null
),

inquiries as
(
SELECT
    i.parent_inquiry_id,
    i.inquiry_id,
    i.table_source,
    i.inquiry_date,
    i.unit_id,
    i.city_id,
    i.currency,
    i.booked_date,
    i.checkin_date,
    i.checkout_date,
    i.length_of_stay,
    i.days_before_arrival,
    i.payment_plan_present,
    d.date
FROM inquiry_facts i
JOIN {{ref('dim_date')}} d ON d.date >= i.checkin_date and d.date < i.checkout_date
),

inquiry_fact_payment as
(
SELECT
    p.inquiry_id,
    p.table_source,
    --p.payment_type_derived,
    p.currency_code as currency,
    sum(case when p.payment_type_derived = 'cash' then round(p.amount_local,4) else 0 end) as cash_payment_local,
    sum(case when p.payment_type_derived = 'cash' then round(p.amount_usd,4) else 0 end) as cash_payment_usd,
    sum(case when p.payment_type_derived = 'credit' then round(p.amount_local,4) else 0 end) as credit_payment_local,
    sum(case when p.payment_type_derived = 'credit' then round(p.amount_usd,4) else 0 end) as credit_payment_usd,
    min(p.created_at)::date as pymnt_type_min_create_date,
    max(p.updated_at)::date as pymnt_type_max_update_date
FROM {{ref('fact_payment')}} p
WHERE table_source is not null
GROUP BY 1,2,3
)
  
SELECT
    i.parent_inquiry_id,
    i.inquiry_id,
    i.table_source,
    i.inquiry_date,
    i.unit_id,
    i.city_id,
    i.currency,
    i.booked_date,
    i.checkin_date,
    i.checkout_date,
    i.length_of_stay,
    i.days_before_arrival,
    i.payment_plan_present,
    p.pymnt_type_min_create_date,
    p.pymnt_type_max_update_date,
    p.currency as payment_currency,
    i.date,
    sum(p.cash_payment_local) as cash_payment_local,
    sum(p.cash_payment_usd) as cash_payment_usd,
    sum(p.credit_payment_local) as credit_payment_local,
    sum(p.credit_payment_usd) as credit_payment_usd,
    sum(round(nvl((p.cash_payment_local/i.length_of_stay),0),4)) as cash_payment_local_by_los,
    sum(round(nvl((p.cash_payment_usd/i.length_of_stay),0),4)) as cash_payment_usd_by_los,
    sum(round(nvl((p.credit_payment_local/i.length_of_stay),0),4)) as credit_payment_local_by_los,
    sum(round(nvl((p.credit_payment_usd/i.length_of_stay),0),4)) as credit_payment_usd_by_los
FROM inquiries i
LEFT JOIN inquiry_fact_payment p ON i.inquiry_id = p.inquiry_id and i.table_source = p.table_source
                                    and upper(trim(i.currency)) = upper(trim(p.currency))
GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17