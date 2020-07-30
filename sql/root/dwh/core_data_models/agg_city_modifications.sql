{{config(materialized='table')}}


WITH inquiry_categories as
(
    SELECT
     parent_inquiry_id,
     parent_inquiry_booked_at,
     parent_inquiry_checkin_dt,
     parent_inquiry_checkout_dt,
     inquiry_id,
     table_source,
     currency_code,
     booked_at,
     checkin_dt,
     checkout_dt,
     final_checkin_dt,
     final_checkout_dt,
     final_booked_at,
     inquiry_level,
     total_local,
     total_local_adj,
     state,
     event_detail,
     event_timestamp,
     cancelled_date,
     inq_unit_id,
     inq_city_id,
     inq_city,
     bill_date,
     invoice_type,
     refund_state,
     charge_local,
     rev_entry,
     rev_booked_at,
     rev_currency_code,
     rev_unit_id,
     booked_flag,
     stay_flag,
     active_or_cancel,
     event_flag,
     inquiry_flag
    FROM dwh.core_data_models.fact_inquiry_type
),


revenue_detailed as
(
    SELECT
        booked_at,
        bill_date,
        unit_id,
        inquiry_id,
        refund_state,
        invoice_type,
        line_item_id,
        item_category,
        item_type,
        lower(trim(item_key)) as item_key,
        table_source,
        currency_code,
        sum(charge_local) as charge_local
    FROM prod_repl.core_data_models.fact_revenue
    GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
),


agg as
(
--STR booked_rev i.e. original booking
    SELECT
        i.event_flag as rev_type_detail,
        'str_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--STR booked_rev i.e. extensions
    SELECT
        i.event_flag as rev_type_detail,
        'str_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('EXTN_AND_RELO','EXTENSION','SAME_INQ_EXT')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--STR booked_rev i.e. relocations
    SELECT
        i.event_flag as rev_type_detail,
        'str_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('RELOCATION')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--STR booked_rev i.e. remaining flag values: modifications, unit_allocate
    SELECT
        i.event_flag as rev_type_detail,
        'str_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('MODIFICATION','UNIT_ALLOCATE')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--STR cancelled_rev i.e. booked_rev until date of cancel, cancelled_rev after
    SELECT
        i.event_flag as rev_type_detail,
        'str_cancelled_rev'::text as rev_type,
        i.cancelled_date::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.active_or_cancel in ('CANCEL')
        and i.table_source = 'inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--STR cancellation_rev i.e. rev due to cancellation (eg: net of booking - refund + taxes + ..etc)
    SELECT
        i.event_flag as rev_type_detail,
        'str_cancellation_rev'::text as rev_type,
        i.cancelled_date::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(case when r.bill_date::date >= i.cancelled_date::date then nvl(r.charge_local,0) else 0 end) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
        (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
        ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.active_or_cancel in ('CANCEL')
        and i.cancelled_date::date is not null
        and r.bill_date::date >= i.cancelled_date::date
        and r.currency_code is not null
        and i.table_source = 'inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--LTR booked_rev i.e. original booking
    SELECT
        i.event_flag as rev_type_detail,
        'ltr_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('INITIAL_BOOKING','INITIAL_INQ_NO_BOOKING')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'lease_inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--LTR booked_rev i.e. extensions
    SELECT
        i.event_flag as rev_type_detail,
        'ltr_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('EXTN_AND_RELO','EXTENSION')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'lease_inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--LTR booked_rev i.e. relocations
    SELECT
        i.event_flag as rev_type_detail,
        'ltr_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('RELOCATION')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'lease_inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--LTR booked_rev i.e. remaining flag values: modifications, unit_allocate
    SELECT
        i.event_flag as rev_type_detail,
        'ltr_booked_rev'::text as rev_type,
        i.final_booked_at::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.event_flag in ('MODIFICATION','UNIT_ALLOCATE')
        and i.active_or_cancel in ('ACTIVE')
        and i.table_source = 'lease_inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--LTR cancelled_rev i.e. booked_rev until date of cancel, cancelled_rev after
    SELECT
        i.event_flag as rev_type_detail,
        'ltr_cancelled_rev'::text as rev_type,
        i.cancelled_date::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(nvl(r.charge_local,0)) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
            (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
            ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.active_or_cancel in ('CANCEL')
        and i.table_source = 'lease_inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7

UNION ALL
--LTR cancellation_rev i.e. rev due to cancellation (eg: net of booking - refund + taxes + ..etc)
    SELECT
        i.event_flag as rev_type_detail,
        'ltr_cancellation_rev'::text as rev_type,
        i.cancelled_date::date as dated,
        i.inquiry_id,
        i.rev_unit_id as unit_id,
        i.currency_code as currency_code_adj,
        r.currency_code as currency_code_rev,
        sum(i.total_local) as amt_adj,
        sum(i.total_local_adj) as amt_local_adj,
        sum(case when r.bill_date::date >= i.cancelled_date::date then nvl(r.charge_local,0) else 0 end) as amt_rev
    FROM inquiry_categories i
    LEFT JOIN
        (
            SELECT
                booked_at,
                bill_date,
                unit_id,
                inquiry_id,
                refund_state,
                invoice_type,
                table_source,
                currency_code,
                sum(charge_local) as charge_local
            FROM revenue_detailed
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
        ) r ON i.inquiry_id = r.inquiry_id and i.table_source = r.table_source
    WHERE 1=1
        and i.active_or_cancel in ('CANCEL')
        and i.cancelled_date::date is not null
        and r.bill_date::date >= i.cancelled_date::date
        and r.currency_code is not null
        and i.table_source = 'lease_inquiries'
    GROUP BY 1, 2, 3, 4, 5, 6, 7
)


SELECT
    d.date,
--    units.unit_id,
    a.city_id,
    a.currency_code_rev as currency_code,
    nvl(sum(case when a.rev_type = 'str_booked_rev' then a.amt_rev end),0) as str_booked,
    nvl(sum(case when a.rev_type = 'str_cancelled_rev' then a.amt_rev end),0) as str_cancelled,
    nvl(sum(case when a.rev_type = 'str_cancellation_rev' then a.amt_rev end),0) as str_cancellation,
    --(str_booked + str_cancelled + str_cancellation) as str_amt,
    nvl(sum(case when a.rev_type = 'ltr_booked_rev' then a.amt_rev end),0) as ltr_booked,
    nvl(sum(case when a.rev_type = 'ltr_cancelled_rev' then a.amt_rev end),0) as ltr_cancelled,
    nvl(sum(case when a.rev_type = 'ltr_cancellation_rev' then a.amt_rev end),0) as ltr_cancellation,
    --(ltr_booked + ltr_cancelled + ltr_cancellation) as ltr_amt,
    (str_booked + ltr_booked) as booked_rev,
    (str_cancelled + ltr_cancelled) as cancelled_rev,
    (str_cancellation + ltr_cancellation) as cancellation_rev,
    (booked_rev + cancelled_rev + cancellation_rev) as total_rev
FROM prod_repl.flatbook_public.dates d
CROSS JOIN ( SELECT distinct unit_id FROM agg ) units
LEFT JOIN  (
             SELECT agg.*, u.city_id
             FROM agg
             LEFT JOIN prod_repl.flatbook.units u ON agg.unit_id = u.id
            ) a  ON a.unit_id = units.unit_id and a.dated = d.date
WHERE 1=1
    and a.city_id is not null
    and a.currency_code_rev is not null
GROUP BY 1, 2, 3
