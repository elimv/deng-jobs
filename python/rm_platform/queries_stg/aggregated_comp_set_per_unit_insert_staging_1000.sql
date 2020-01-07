    insert into dwh_dev.staging.aggregated_comp_set_per_unit_1000
    (
    with sub_totals as
    (
    select
        unit_id,
        target_date,
        sum(is_occupied) as occ_rate_num, --All comps are weighted equally. If that changes this will be a weighted sum
        sum(is_available) as occ_rate_den,
        sum(price*is_occupied) as adr_num,
        sum(cc.comp_weight * is_occupied) as adr_den,
        sum(price*is_available*(1-is_occupied)) as av_adr_num,
        sum((1-is_occupied)*is_available) as av_adr_den,
        count(sonder_ucid) as comp_count,
        listagg(distinct currency) as currency
    from rm_platform_staging.rm_platform.competitive_calendars cc
    join rm_platform_staging.rm_platform.competitive_set cs using(unit_id, sonder_ucid)
    where distance_meters*0.00062137 <= 1000
    group by
        unit_id,
        target_date
    )

    select
        sub_totals.unit_id,
        pub.internal_ref,
        sub_totals.target_date,
        case when occ_rate_den > 0 then occ_rate_num/occ_rate_den else null end as occupancy_rate,
        case when adr_den > 0 then adr_num/adr_den else null end as average_daily_rate,
        case when av_adr_den > 0 then av_adr_num/av_adr_den else null end as available_adr,
        sub_totals.currency,
        uoc.building_id,
        uoc.neighborhood,
        uoc.neighborhood_id,
        uoc.city,
        uoc.city_id,
        uoc.br_count,
        dp.price as unit_price,
        uoc.occupancy_t_0 as unit_occupancy,
        uoc.availability_t_0 as unit_availability,
        comp_count,
        1000 as distance_miles
    from sub_totals
    join prod_repl.dashboards.units_derived pub on sub_totals.unit_id = pub.id
    join rm_platform_staging.prod_sync.date_pricings dp on sub_totals.unit_id = dp.unit_id and  sub_totals.target_date = dp.price_dt
    join rm_platform_staging.rm_platform.unit_occupancy_calendar uoc on uoc.unit_id=sub_totals.unit_id and uoc.target_date=sub_totals.target_date
    )