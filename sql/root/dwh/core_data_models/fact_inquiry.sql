{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


with currency as (
    SELECT date  
    ,currency_code
    ,us_exchange_rate
    
    FROM {{ref('dim_currency')}}

    UNION

    SELECT dcp.date
    ,dcp.currency_code
    ,dcp.rolling_average_rate as us_exchange_rate
    
    FROM {{ref('dim_currency_planning')}} dcp
    LEFT JOIN {{ref('dim_currency')}} dc on dcp.date=dc.date and dcp.currency_code=dc.currency_code
    WHERE dc.date is null 
),



revenue as (
    SELECT r.date_status_id as inquiry_id
   ,r.table_source
   ,r.date
   ,fi.currency_code
   ,coalesce(sum(r.total_rev),0) as total_rev
   ,coalesce(sum(r.room_rev),0) as room_rev
   ,coalesce(sum(r.net_rev),0) as net_rev
   ,coalesce(sum(r.total_rev),0)/coalesce(max(fx.us_exchange_rate),1)  as total_local
   ,coalesce(sum(r.room_rev),0)/coalesce(max(fx.us_exchange_rate),1)  as room_local
   ,coalesce(sum(r.net_rev),0)/coalesce(max(fx.us_exchange_rate),1)  as net_local

    FROM {{ref('agg_unit_economics_daily')}} r 
    JOIN {{ref('fact_inquiry_stage')}} fi ON r.date_status_id = fi.inquiry_id and r.table_source = fi.table_source
    LEFT JOIN currency fx on r.date = fx.date and fi.currency_code = fx.currency_code
    GROUP BY 1,2,3,4
),

revenue_total as (
    SELECT inquiry_id
    ,table_source
    ,sum(total_rev) as total_rev
    ,sum(room_rev) as room_rev
    ,sum(net_rev) as net_rev
    ,sum(total_local) as total_local
    ,sum(room_local) as room_local
    ,sum(net_local) as net_local

    FROM revenue
    GROUP BY 1,2
)

SELECT
    fi.inquiry_id
    ,fi.inquiry_dt
    ,fi.created_at
    ,fi.guest_account_id
    ,fi.unit_id
    ,fi.city_id
    ,fi.city
    ,fi.country
    ,fi.timezone
    ,fi.currency_code
    ,fi.check_in_dt
    ,fi.check_out_dt
    ,fi.length_of_stay
    ,fi.days_before_arrival
    ,fi.booking_id
    ,fi.booked_at
    ,fi.updated_at
    ,fi.cancelled_date
    ,fi.state
    ,fi.state_derived
    ,fi.payment_plan_present
    ,fi.lts_no_shuffling
    ,fi.rental_site_id
    ,fi.rental_site_name
    ,fi.booking_mode
    ,fi.inquiry_type
    ,fi.table_source
    ,nvl(rev.total_local, fi.total_local) as total_local
    ,fi.taxes_local
    ,fi.cleaning_local
    ,fi.channel_commission_local
    ,fi.discounts_local
    ,fi.incidentals_local
    ,fi.base_local
    ,fi.hospitality_discount_local
    ,coalesce(rev.room_local,0) as room_local
    ,coalesce(rev.net_local,0) as net_local
    ,coalesce(rev.total_rev,0) as total_rev
    ,coalesce(rev.room_rev,0) as room_rev
    ,coalesce(rev.net_rev,0) as net_rev
FROM {{ref('fact_inquiry_stage')}} fi 
LEFT JOIN revenue_total rev on rev.inquiry_id = fi.inquiry_id and rev.table_source = fi.table_source

