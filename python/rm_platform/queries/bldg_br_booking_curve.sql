with final_query as (
    with t14_bookings as (
    SELECT
        f.city,
        u.bedroom_count as br_count,
        date_trunc('day',booked_at)::date as booked_at,
        (case when datediff('day',check_in_dt, check_out_dt) >= 14 then 1 else 0 end) as extended_stay,
        f.length_of_stay as booked_nights
    FROM prod_repl.core_data_models.fact_inquiry f
    JOIN prod_repl.core_data_models.dim_unit u ON f.unit_id = u.id
    WHERE f.state in ('rented','completed','booked')
        and booked_at between current_date()-14 and current_date()-1
        and u.corporate_sales_booking != TRUE
        ),

    city_overview as (
    SELECT
        city,
        br_count,
        booked_at,
        sum(case when extended_stay = 1 then booked_nights else 0 end) as extended_stay_bookings,
        sum(booked_nights) as total_bookings,
        (case when round(extended_stay_bookings/total_bookings,2) < 0.20 then 0.20
              when round(extended_stay_bookings/total_bookings,2) > 0.80 then 0.80
                  else round(extended_stay_bookings/total_bookings,2) end) as percentage_es,
        round(1-percentage_es,2) as percentage_str
    FROM t14_bookings
    GROUP BY 1,2,3
    HAVING total_bookings > 0 --added
    ),

    bc_weights as (
    SELECT
        c.city,
        c.br_count,
        round(avg(percentage_es),3) as percentage_es,
        round(avg(percentage_str),3) as percentage_str
    FROM city_overview c
    GROUP BY 1,2
    ),

    str_booking_curve as (
    SELECT city,
        case when property_size = '3+' then '4' else property_size end as property_size, --to avoid '3+' error
        stay_type,
        target_date,
        snapshot_date,
        round(booking_pct,3) as booking_pct,
        load_date,
        target_date - snapshot_date as dba  --added to easily join to es in later subquery
    FROM rm_platform.rds_sync.covid_booking_progress_by_stay
    WHERE stay_type = '<14'
      and load_date = (SELECT max(load_date) FROM rm_platform.rds_sync.covid_booking_progress_by_stay)
      and target_date = current_date() --added to remove duplicates (sanity check)
    --and city = 'Mexico City'
    ),

    es_booking_curve as (
        with bookings as (
        SELECT
            cdm.date::date as stay_date
            ,du.id as unit_id
            ,du.city
            ,du.building_ref
            ,du.bedroom_count AS bedroom_count
            ,fi.inquiry_id
            ,cdm.date::date - fi.booked_at::date as dba
            ,case when cdm.date_status_derived in ('st_booked', 'lt_booked') then 1 else 0 end as room_nights
            ,fi.length_of_stay as los
        FROM prod_repl.core_data_models.agg_unit_economics_daily as cdm
        LEFT JOIN prod_repl.core_data_models.dim_unit as du ON du.id = cdm.unit_id
        LEFT JOIN prod_repl.core_data_models.fact_inquiry as fi ON cdm.date_status_id = fi.inquiry_id
            and cdm.table_source = fi.table_source
            and cdm.date_status_derived in ('st_booked', 'lt_booked')
            where cdm.date_status_derived is not null
            and cdm.date_status_derived != 'not available'
            --and cdm.days_on_str > 90 --removed
            and du.corporate_sales_booking != TRUE --added to remove LTR units
        ),

        segment_bookings as (
        SELECT *,
            count(distinct unit_id) over(partition by city, building_ref,bedroom_count) as segment_size
        FROM bookings
        ),

        es_roomnights as (
        SELECT
            city,
            case when to_char(bedroom_count) >= 4 then '4' else to_char(bedroom_count) end as br_adj,
            dba,
            sum(room_nights) as rns,
            sum(rns) over(partition by city, br_adj) as total_rns,
            rns/total_rns as bpc
        FROM segment_bookings
        WHERE stay_date between current_date() -45 and current_date()-1
            and dba between 0 and 120 --changed from 90 to 120 given AIRDna data is now available until 120 DBA
            --and segment_size >= 2
            and los >= 14
        GROUP BY 1,2,3
        )

        SELECT
            city,
            br_adj as property_size,
            dba,
            round(sum(bpc) over (partition by city, br_adj order by city, br_adj, dba desc rows between unbounded preceding and current row),3) as booking_pct
        FROM es_roomnights
    ),

    bc_segments as (
    SELECT distinct city, property_size, city_id, target_date, snapshot_date, target_date-snapshot_date as dba
    FROM rm_platform.rds_sync.covid_booking_progress_by_stay
    WHERE load_date = (SELECT max(load_date) FROM rm_platform.rds_sync.covid_booking_progress_by_stay)
    --and city = 'Denver'
    --and property_size = '2'
    ),

    bc_segments_adjusted as (
    SELECT
        city,
        case when property_size = '3+' then '4' else property_size end as property_size,
        city_id,
        target_date,
        snapshot_date,
        dba
    FROM bc_segments
    ),

    bc_values as (
    SELECT
        b.*,
        round(s.booking_pct,3) as str_booking_pct,
        e.booking_pct as es_booking_pct,
        (case when e.booking_pct is null and lag(e.booking_pct) ignore nulls over (partition by b.city, b.property_size, b.target_date order by b.DBA desc) is null then 0
              when e.booking_pct is null and lag(e.booking_pct) ignore nulls over (partition by b.city, b.property_size, b.target_date order by b.DBA desc) is not null then lag(e.booking_pct) ignore nulls over (partition by b.city, b.property_size, b.target_date order by b.DBA desc)
              else e.booking_pct end) as new_es_booking_pct
    FROM bc_segments_adjusted b
    JOIN str_booking_curve s ON b.city = s.city
        and b.property_size = s.property_size and b.DBA = s.DBA --instead of joining on both target-date and snapshot-date, I joined by DBA given the internal Sonder ES query
    LEFT JOIN es_booking_curve e ON b.city = e.city --changed to left join
        and b.property_size = e.property_size and b.DBA = e.DBA
    )

    SELECT
        b.city,
        b.property_size::char as property_size,
        b.target_date - b.snapshot_date as dba,
        b.city_id,
        b.target_date,
        b.snapshot_date,
        case when dba = 0 and new_es_booking_pct = 0 then true else false end as criterion_3, --criterion for sonder segments that have very little interanl sonder data to use airbnb bpcs instead
        count(distinct criterion_3) over(partition by b.city, b.property_size) as criterion_4, --column where 2 = only use airbnb bpcs, 1 = weight both sonder and airbnb based on booked-nights trailing 14 days. this doesn't need to be partitioned by target-date because every target-date has the same bpc
        w.percentage_str,
        w.percentage_es,
        b.str_booking_pct,
        b.new_es_booking_pct,
        round(case when criterion_4 = 2 then 1 when criterion_4 = 1 then w.percentage_str else 'Error' end,3) as percentage_str_adj,--new: takes true str weight if criterion 4 =1, or sets it equal to 100% if criterion 4 is = 2
        round((1-percentage_str_adj),3) as percentage_es_adj, --new
        round((b.str_booking_pct * w.percentage_str) + (b.new_es_booking_pct * w.percentage_es),3) as booking_pct,--use when criterion_4 = 1
        round((b.str_booking_pct * percentage_str_adj) + (b.new_es_booking_pct * percentage_es_adj),3) as booking_pct_new, --use when criterion_4 = 2
        --case when dba = 0 and booking_pct < 1 then 'Exclude' else 'Include' end as criterion_1, --added: booking_pct will be less than 1 at 0 dba if there is no Sonder internal bpc, in which case we should use booking_pct_new
        --count(distinct criterion_1) over(partition by b.city, b.property_size) as criterion_2, --added
        case when percentage_str_adj <> w.percentage_str then 1 else 0 end as ultimate_criterion --this is just a sanity-check
    FROM bc_values b
    JOIN bc_weights w ON b.city = w.city
        and (case when b.property_size in ('3+','4+') then left(b.property_size,1)  else b.property_size end) = to_char(w.br_count)
        and property_size in ('0','1','2','3','4') --added to exclude property_size 01 that will be calculated later in query using a Sonder unit-weighted approach
        ),

one_bedroom_bpcs as (
SELECT
    city,
    property_size,
    DBA,
    city_id,
    target_date,
    snapshot_date,
    round(booking_pct_new,3) as booking_pct_one_bedroom
FROM final_query
WHERE property_size ='1'),

studio_bpcs as (
SELECT
    city,
    property_size,
    DBA,
    city_id,
    target_date,
    snapshot_date,
    round(booking_pct_new,3) as booking_pct_studio
FROM final_query
WHERE property_size = '0'),

studios_one_bedrooms_bpc as (
SELECT
    city,
    property_size,
    dba,
    city_id,
    target_date,
    snapshot_date,
    booking_pct_studio,
    booking_pct_one_bedroom
FROM one_bedroom_bpcs
LEFT JOIN studio_bpcs USING (city, dba,target_date)
),

weights_studios_ones as (
SELECT distinct
    city,
    bedroom_count as property_size,
    --current_date()-bookable_at::date as days_live,
    count(*) over(partition by city, bedroom_count) as segment_size,
    count(*) over(partition by city) as segment_total,
    round(segment_size/segment_total,3) as percentage
FROM prod_repl.core_data_models.dim_unit
WHERE bedroom_count in (0,1)
    and life_status in ('complete','on_boarding')
    and bookable_at is not null
    and current_date()-bookable_at::date > 90
),

booking_curve_0_1 as (
SELECT
    so.city,
    case when so.property_size = '1' then '01' else 'error' end as property_size,
    so.dba,
    so.city_id,
    so.target_date,
    so.snapshot_date,
    case when booking_pct_studio is null then booking_pct_one_bedroom else booking_pct_studio end as booking_pct_studio_new,
    case when booking_pct_one_bedroom is null then 0 else booking_pct_one_bedroom end as booking_pct_one_bedroom_new,
    ww.percentage as percentage_1brs,
    1 - percentage_1brs as percentage_studios,
    round((booking_pct_studio_new * percentage_studios) + (percentage_1brs * booking_pct_one_bedroom_new),3) as booking_pct_new
FROM studios_one_bedrooms_bpc so
JOIN weights_studios_ones ww on so.city = ww.city and so.property_size = ww.property_size
),

ultimate_subquery as (
SELECT
    booking_curve_0_1.city,
    booking_curve_0_1.property_size,
    booking_curve_0_1.dba,
    booking_curve_0_1.city_id,
    booking_curve_0_1.target_date,
    booking_curve_0_1.snapshot_date,
    booking_curve_0_1.booking_pct_new
FROM booking_curve_0_1
UNION ALL
SELECT
    final_query.city,
    final_query.property_size AS property_size,
    final_query.DBA,
    final_query.city_id,
    final_query.target_date,
    final_query.snapshot_date,
    final_query.booking_pct_new
FROM final_query
),

final_sub as (
SELECT
    city,
    case when property_size = '4' then '3+' else property_size end as property_size,
    dba,
    city_id,
    target_date,
    snapshot_date,
    round(booking_pct_new,3) as booking_pct
FROM ultimate_subquery
),

final_bpc_sub as (
SELECT *,
sum(booking_pct) over(partition by city, property_size, target_date) as old_sum
FROM final_sub
),

otb_or_subquery as (
    with building_closures as (
    SELECT distinct
        cdm.date::date as date
        ,du.building_ref
        ,sum(case when lower(cdm.date_status_derived) in ('internal_hold') then 1 else 0 end) over (partition by cdm.date::date, du.building_ref) as count_holds //all holds
        ,sum(case when cdm.date_status_derived is not null then 1 else 0 end) over (partition by cdm.date::date, du.building_ref) as count_inventory //all units in a building
        ,case when count_holds > 2 and count_holds = count_inventory then 1 else 0 end as closure_flag //building is closed if holds count = unit count and unit count > 2
    FROM prod_repl.core_data_models.agg_unit_economics_daily as cdm
    LEFT JOIN prod_repl.core_data_models.dim_unit as du ON du.id = cdm.unit_id
    where 1=1 and lower(cdm.date_status_derived) != 'not available'
    ),

    query as (
    SELECT
        cdm.date::date as stay_date
        ,case when dayname(stay_date) in ('Fri', 'Sat') then 1 else 0 end as weekend_flag
        ,du.id as unit_id
        ,du.internal_ref
        ,du.city
        ,du.building_ref
        ,du.bookable_at::date as bookable_at
        ,du.approx_dead_date::date as dead_date
        ,case when du.hotel_product = true then 'Hotel' else du.bedroom_count::string end as bedroom_count_adj
        ,fi.inquiry_id
        ,fia.parent_inquiry_booked_at::date as booked_at
        ,cdm.date::date - fi.booked_at::date as dba
        ,fi.check_in_dt::date as arrival
        ,fi.check_out_dt::date as departure
        ,fi.check_out_dt::date - fi.check_in_dt::date as los
        ,fi.rental_site_name as channel
        ,fi.booking_mode
        ,cdm.date_status_derived
        ,case when (cdm.date_status_derived in ('st_booked', 'st_available', 'lt_booked', 'lt_available', 'Employee', 'Partner')
                or (cdm.date_status_derived = 'internal_hold' and stay_date between du.bookable_at::date and du.approx_dead_date))
                and (ih.ih_category is null or ih.ih_category not in ('Onboarding/Offboarding/Refresh'))
                and bc.closure_flag = 0 then 1 else 0 end as bookable_hard
        ,case when cdm.date_status_derived in ('st_booked', 'st_available', 'lt_booked', 'lt_available') then 1 else 0 end as bookable_soft
        ,case when cdm.date_status_derived in ('st_booked', 'lt_booked') then 1 else 0 end as room_nights
        ,case when cdm.date_status_derived in ('internal_hold') and stay_date between du.bookable_at::date and du.approx_dead_date then 1 else 0 end as internal_holds
        ,case when cdm.date_status_derived in ('Employee') then 1 else 0 end as employee_rns
        ,case when cdm.date_status_derived in ('st_booked', 'lt_booked') and cdm.date::date = fi.check_out_dt::date - 1 then 1 else 0 end as departures
    FROM prod_repl.core_data_models.agg_unit_economics_daily as cdm

    LEFT JOIN prod_repl.core_data_models.dim_unit as du ON du.id = cdm.unit_id --units

    LEFT JOIN prod_repl.core_data_models.fact_inquiry as fi ON cdm.date_status_id = fi.inquiry_id -- inquiries
        and cdm.table_source = fi.table_source and cdm.date_status_derived in ('st_booked', 'lt_booked')
    LEFT JOIN prod_repl.core_data_models.fact_inquiry_adjustment as fia ON fi.inquiry_id = fia.inquiry_id
        and cdm.table_source = fia.table_source

    LEFT JOIN prod_repl.dashboards.internal_holds as ih ON ih.id = cdm.date_status_id and cdm.date_status = 'internal_hold' --availability
    LEFT JOIN building_closures as bc ON bc.building_ref = du.building_ref and bc.date = cdm.date::date

    LEFT JOIN (select distinct * from prod_repl.dashboards.price_histories) as ph --availability
        ON cdm.unit_id = ph.unit_id and cdm.date::date = ph.price_dt
          and ph.recorded_date = case when cdm.date_status_derived in ('st_booked', 'lt_booked') then fi.booked_at::date else current_date - 1 end
    LEFT JOIN (select distinct * from prod_repl.dashboards.price_histories_new) as phn
        ON cdm.unit_id = phn.unit_id and cdm.date::date = phn.target_date
          and phn.snapshot_date = case when cdm.date_status_derived in ('st_booked', 'lt_booked') then fi.booked_at::date else current_date - 1 end
    WHERE 1=1
        and cdm.date_status_derived is not null
        and cdm.date_status_derived != 'not available'
        and stay_date = current_date() + 120 --looking only at OR at 120 DBA for BC purposes
    ),

    segment_or_120 as (
    SELECT distinct
        city,
        building_ref,
        bedroom_count_adj,
        stay_date as target_date,
        round(avg(room_nights/bookable_soft) over(partition by city, building_ref, bedroom_count_adj),3) as segment_soft_or, --use hard or if discussion with allie on delta to bc changes to that?
        count(internal_ref) over(partition by city, building_ref, bedroom_count_adj) as seg_size
    FROM query
    WHERE bookable_soft > 0
    )

SELECT
    city,
    building_ref,
    case when bedroom_count_adj = 'Hotel' then '1' else bedroom_count_adj end as property_size_true, --be careful given Dubai has 5/6 BRs, they need a unique BC if OTB OR is different given all 4+ properties are categorized with the 3+ BPC
    case when bedroom_count_adj = 'Hotel' then '1' when bedroom_count_adj >= 4 then '3+' else bedroom_count_adj end as property_size,
    1 - (case when (segment_soft_or > 0 and segment_soft_or > 0.2) then 0.2 when (segment_soft_or > 0 and segment_soft_or < 0.2) then segment_soft_or else 0 end) as or_adjustment
FROM segment_or_120
WHERE seg_size >= 6
),

final_dataset as (
SELECT
    f.city,
    f.city_id,
    o.building_ref,
    f.property_size,
    o.property_size_true,
    f.target_date,
    f.dba,
    f.booking_pct,
    f.old_sum,
    o.or_adjustment,
    (f.old_sum * o.or_adjustment) as new_sum,
    round(((booking_pct/f.old_sum)*new_sum)+(1-o.or_adjustment),3) as adjusted_bpc
FROM otb_or_subquery o
LEFT JOIN final_bpc_sub f USING (city, property_size)
)

SELECT
    city,
    city_id,
    building_ref,
    nvl(property_size,'0')                  as property_size,
    nvl(property_size_true,'0')             as property_size_true,
    nvl(target_date, to_date('1999-12-31')) as target_date,
    nvl(dba,0)                              as dba,
    nvl(booking_pct,0)                      as booking_pct,
    nvl(old_sum,0)                          as old_sum,
    nvl(or_adjustment,0)                    as or_adjustment,
    nvl(new_sum,0)                          as new_sum,
    nvl(adjusted_bpc,0)                     as adjusted_bpc
FROM final_dataset
WHERE 1=1
    and city is not null
    and city_id is not null
    and building_ref is not null