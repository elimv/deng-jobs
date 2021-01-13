{{
    config(
        materialized="table",
        schema = "staging",
        post_hook=["alter schema {{ this.schema }} SWAP WITH {{ target.schema }}"]
    )
}}

---- Below blocks are to take care of dependency issue with DBT 
WITH dummy_cte_monthly_agg as
(
SELECT * FROM {{ ref('agg_unit_economics_monthly') }}  WHERE 1=0
),

dummy_cte_fact_inquiry as
(
SELECT * FROM {{ ref('fact_inquiry') }}  WHERE 1=0
),

dummy_cte_agg_ue_model as
(
SELECT * FROM {{ ref('v_agg_unit_economics_model') }}  WHERE 1=0
)



SELECT
    concat(du.unit_id, date_trunc('month', du.date)) as primary_key,
    du.unit_id,
    date_trunc('month', du.date) as month_date,
    last_day(date_trunc('month',du.date)) as days_in_month,
    sum(du.str_base) as str_base,
    sum(du.str_cleaning) as str_cleaning,
    sum(du.str_incidentals) as str_incidentals,
    sum(du.str_channel_commission) as str_channel_commission,
    sum(du.str_discounts) as str_discounts,
    sum(du.str_cancelled_stay) as str_cancelled_stay,
    sum(du.str_cancellation_voucher_stay) as str_cancellation_voucher_stay,
    sum(du.str_cancelled) as str_cancelled,
    sum(du.str_cancellation_voucher) as str_cancellation_voucher,
    sum(du.str_net) as str_net,
    sum(du.str_room) as str_room,
    sum(du.str_total) as str_total,
    sum(du.ltr_base) as ltr_base,
    sum(du.ltr_cleaning) as ltr_cleaning,
    sum(du.ltr_incidentals) as ltr_incidentals,
    sum(du.ltr_channel_commission) as ltr_channel_commission,
    sum(du.ltr_discounts) as ltr_discounts,
    sum(du.ltr_cancelled_stay) as ltr_cancelled_stay,
    sum(du.ltr_cancellation_voucher_stay) as ltr_cancellation_voucher_stay,
    sum(du.ltr_cancelled) as ltr_cancelled,
    sum(du.ltr_cancellation_voucher) as ltr_cancellation_voucher,
    sum(du.ltr_net) as ltr_net,
    sum(du.ltr_room) as ltr_room,
    sum(du.ltr_total) as ltr_total,
    sum(du.net_rev) as net_rev,
    sum(du.room_rev) as room_rev,
    sum(du.total_rev)  as total_rev,
    sum(du.base_rev) as base_rev,
    sum(du.cleaning_rev) as cleaning_rev,
    sum(du.incidentals_rev) as incidentals_rev,
    sum(du.channel_commission_rev) as channel_commission_rev,
    sum(du.discounts_rev) as discounts_rev,
    sum(du.cancelled_stay_rev) as cancelled_stay_rev,
    sum(du.cancellation_voucher_stay_rev) as cancellation_voucher_stay_rev,
    sum(du.cancelled_rev) as cancelled_rev,
    sum(du.cancellation_voucher_rev) as cancellation_voucher_rev,
    sum(du.cash_payment) as cash_payment,
    sum(du.credit_payment) as credit_payment,
    --local currency revenues
    sum(du.str_base_local) as str_base_local,
    sum(du.str_cleaning_local) as str_cleaning_local,
    sum(du.str_incidentals_local) as str_incidentals_local,
    sum(du.str_channel_commission_local) as str_channel_commission_local,
    sum(du.str_discounts_local) as str_discounts_local,
    sum(du.str_cancelled_stay_local) as str_cancelled_stay_local,
    sum(du.str_cancellation_voucher_stay_local) as str_cancellation_voucher_stay_local,
    sum(du.str_cancelled_local) as str_cancelled_local,
    sum(du.str_cancellation_voucher_local) as str_cancellation_voucher_local,
    sum(du.str_net_local) as str_net_local,
    sum(du.str_room_local) as str_room_local,
    sum(du.str_total_local) as str_total_local,
    sum(du.ltr_base_local) as ltr_base_local,
    sum(du.ltr_cleaning_local) as ltr_cleaning_local,
    sum(du.ltr_incidentals_local) as ltr_incidentals_local,
    sum(du.ltr_channel_commission_local) as ltr_channel_commission_local,
    sum(du.ltr_discounts_local) as ltr_discounts_local,
    sum(du.ltr_cancelled_stay_local) as ltr_cancelled_stay_local,
    sum(du.ltr_cancellation_voucher_stay_local) as ltr_cancellation_voucher_stay_local,
    sum(du.ltr_cancelled_local) as ltr_cancelled_local,
    sum(du.ltr_cancellation_voucher_local) as ltr_cancellation_voucher_local,
    sum(du.ltr_net_local) as ltr_net_local,
    sum(du.ltr_room_local) as ltr_room_local,
    sum(du.ltr_total_local) as ltr_total_local,
    sum(du.net_rev_local) as net_rev_local,
    sum(du.room_rev) as room_rev_local,
    sum(du.total_rev_local)  as total_rev_local,
    sum(du.base_rev_local) as base_rev_local,
    sum(du.cleaning_rev_local) as cleaning_rev_local,
    sum(du.incidentals_rev_local) as incidentals_rev_local,
    sum(du.channel_commission_rev_local) as channel_commission_rev_local,
    sum(du.discounts_rev_local) as discounts_rev_local,
    sum(du.cancelled_stay_rev_local) as cancelled_stay_rev_local,
    sum(du.cancellation_voucher_stay_rev_local) as cancellation_voucher_stay_rev_local,
    sum(du.cancelled_rev_local) as cancelled_rev_local,
    sum(du.cancellation_voucher_rev_local) as cancellation_voucher_rev_local,
    sum(du.cash_payment_local) as cash_payment_local,
    sum(du.credit_payment_local) as credit_payment_local,
    sum(case when du.date_status_derived = 'st_booked' then 1.0 else 0 end)/1.0::float as st_booked_days,
    sum(case when du.date_status_derived = 'st_booked' or du.date_status_derived = 'st_available' then 1.0 else 0 end)/1.0::float as st_available_days,
    sum(case when du.date_status_derived = 'lt_booked' then 1.0 else 0 end)/1.0::float as lt_booked_days,
    sum(case when du.date_status_derived = 'lt_booked' or du.date_status_derived = 'lt_available' then 1.0 else 0 end)/1.0::float as lt_available_days,
    sum(case when du.date_status_derived = 'st_booked' or du.date_status_derived = 'lt_booked'  or du.date_status_derived = 'st_available' or du.date_status_derived = 'lt_available' then 1.0 else 0 end)/1.0::float as total_available_days,
    sum(case when du.date_status_derived = 'st_booked' or du.date_status_derived = 'lt_booked' then 1.0 else 0 end)/1.0::float as total_booked_days,
    sum(case when coalesce(du.date_status_derived, 'not available') = 'not available' then 0 else 1 end) / (1.0 * extract( day from last_day(date_trunc('month', du.date)))) as implied_units,
    sum(case when du.date_status_derived in ('Employee','Partner') then 1.0 else 0 end)/1.0::float as blocked_days,
    s.name as source,
    du.currency as currency
FROM {{ ref('agg_unit_economics_daily_local') }} du
LEFT JOIN {{ source('flatbook', 'units') }} u ON u.id = du.unit_id
LEFT JOIN {{ source('flatbook', 'sources') }} s ON u.source_id = s.id



{% if is_incremental() %}
  WHERE du.updated_at::timestamp_ntz > (SELECT dateadd('day',-1,max(updated_at::timestamp_ntz)) FROM {{ this }} )
{% endif %}

GROUP BY 1,2,3,4,s.name,du.currency