{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

-- get inquiry attributes
-- unique inquiries
with fact_booking_activity as (
SELECT
    parent_inquiry_id,
    inquiry_id,
    table_source,
    checkin_dt as src_checkin_dt,
    checkout_dt as src_checkout_dt,
    final_checkin_dt as checkin_dt,
    final_checkout_dt as checkout_dt,
    booked_days,
    length_of_stay,
    days_before_arrival,
    timezone,
    inquiry_level,
    row_number() over (partition by parent_inquiry_id, inquiry_id, table_source order by inquiry_level asc, updated_at asc) as rn
FROM prod_repl.core_data_models.fact_booking_activity
),

-- get fact_revenue columns for above inquiries
fact_revenue_booking_activity as (
SELECT
    r.date,
    r.activity_dt,
    r.bill_date,
    r.unit_id,
    r.inquiry_id,
    r.charge_local,
    r.currency_code,
    r.booked_date_min as booked_date,
    r.cancelled_date_final as cancelled_date,
    r.parent_inquiry_id,
    r.table_source,
    b.checkin_dt,
    b.checkout_dt,
    b.booked_days,
    b.length_of_stay,
    b.days_before_arrival,
    r.flag
FROM prod_repl.core_data_models.fact_revenue_booking_activity r
LEFT JOIN fact_booking_activity b
    ON r.inquiry_id = b.inquiry_id and
        r.parent_inquiry_id = b.parent_inquiry_id and
        r.table_source = b.table_source
WHERE b.rn = 1
),

revenue_by_activity as (
SELECT
    date,
    parent_inquiry_id,
    table_source,
    inquiry_id,
    unit_id,
    currency_code,
    sum(charge_local) as charge_local,
    checkin_dt,
    checkout_dt,
    booked_days,
    length_of_stay,
    days_before_arrival,
    flag
FROM fact_revenue_booking_activity
GROUP BY 1,2,3,4,5,6,8,9,10,11,12,13
),
/*
final as (
SELECT
    date,
    parent_inquiry_id,
    table_source,
    inquiry_id,
    unit_id,
    currency_code,
    charge_local,
    checkin_dt,
    checkout_dt,
    booked_days,
    length_of_stay,
    days_before_arrival,
    flag,
    row_number() over (partition by date, parent_inquiry_id, table_source, inquiry_id, unit_id, currency_code order by flag) as rn2
FROM revenue_by_activity
)

select * from final
where rn2 > 1
--inquiry_id in (1064721,1066014)
order by parent_inquiry_id, inquiry_id
*/
select * from revenue_by_activity
