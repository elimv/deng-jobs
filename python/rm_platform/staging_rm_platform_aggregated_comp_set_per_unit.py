import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_rmp_competitive_set = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.competitive_set''')
rmp_competitive_set_count = count_rmp_competitive_set.fetchone()

count_rmp_competitive_calendars = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.competitive_calendars''')
rmp_competitive_calendars_count = count_rmp_competitive_calendars.fetchone()

count_flatbook_derived_units = RMP_STG.execute('''select count(*) as count from prod_repl.dashboards.units_derived''')
flatbook_derived_units_count = count_flatbook_derived_units.fetchone()

count_prod_sync_date_pricings = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.date_pricings''')
prod_sync_date_pricings_count = count_prod_sync_date_pricings.fetchone()

count_rmp_unit_occ_calendar = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.unit_occupancy_calendar''')
rmp_unit_occ_calendar_count = count_rmp_unit_occ_calendar.fetchone()

record_count_check = rmp_competitive_set_count[0] * rmp_competitive_calendars_count[0] * flatbook_derived_units_count[0] * prod_sync_date_pricings_count[0] * rmp_unit_occ_calendar_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit_0_2 as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit_0_3 as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit_0_5 as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit_0_75 as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit_1 as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit_3 as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit_1000 as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set_per_unit as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=0);
    ''')
    print("staging table created...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit_0_2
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
    where distance_meters*0.00062137 <= 0.2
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
        0.2 as distance_miles
    from sub_totals 
    join prod_repl.dashboards.units_derived pub on sub_totals.unit_id = pub.id
    join rm_platform_staging.prod_sync.date_pricings dp on sub_totals.unit_id = dp.unit_id and  sub_totals.target_date = dp.price_dt
    join rm_platform_staging.rm_platform.unit_occupancy_calendar uoc on uoc.unit_id=sub_totals.unit_id and uoc.target_date=sub_totals.target_date
    )
    ''')
    print("staging table populated for 0.2 miles distance threshold...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit_0_3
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
    where distance_meters*0.00062137 <= 0.3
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
        0.3 as distance_miles
    from sub_totals 
    join prod_repl.dashboards.units_derived pub on sub_totals.unit_id = pub.id
    join rm_platform_staging.prod_sync.date_pricings dp on sub_totals.unit_id = dp.unit_id and  sub_totals.target_date = dp.price_dt
    join rm_platform_staging.rm_platform.unit_occupancy_calendar uoc on uoc.unit_id=sub_totals.unit_id and uoc.target_date=sub_totals.target_date
    )
    ''')
    print("staging table populated for 0.3 miles distance threshold...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit_0_5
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
    where distance_meters*0.00062137 <= 0.5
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
        0.5 as distance_miles
    from sub_totals 
    join prod_repl.dashboards.units_derived pub on sub_totals.unit_id = pub.id
    join rm_platform_staging.prod_sync.date_pricings dp on sub_totals.unit_id = dp.unit_id and  sub_totals.target_date = dp.price_dt
    join rm_platform_staging.rm_platform.unit_occupancy_calendar uoc on uoc.unit_id=sub_totals.unit_id and uoc.target_date=sub_totals.target_date
    )
    ''')
    print("staging table populated for 0.5 miles distance threshold...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit_0_75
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
    where distance_meters*0.00062137 <= 0.75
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
        0.75 as distance_miles
    from sub_totals 
    join prod_repl.dashboards.units_derived pub on sub_totals.unit_id = pub.id
    join rm_platform_staging.prod_sync.date_pricings dp on sub_totals.unit_id = dp.unit_id and  sub_totals.target_date = dp.price_dt
    join rm_platform_staging.rm_platform.unit_occupancy_calendar uoc on uoc.unit_id=sub_totals.unit_id and uoc.target_date=sub_totals.target_date
    )
    ''')
    print("staging table populated for 0.75 miles distance threshold...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit_1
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
    where distance_meters*0.00062137 <= 1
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
        1 as distance_miles
    from sub_totals 
    join prod_repl.dashboards.units_derived pub on sub_totals.unit_id = pub.id
    join rm_platform_staging.prod_sync.date_pricings dp on sub_totals.unit_id = dp.unit_id and  sub_totals.target_date = dp.price_dt
    join rm_platform_staging.rm_platform.unit_occupancy_calendar uoc on uoc.unit_id=sub_totals.unit_id and uoc.target_date=sub_totals.target_date
    )
    ''')
    print("staging table populated for 1 miles distance threshold...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit_3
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
    where distance_meters*0.00062137 <= 3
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
        3 as distance_miles
    from sub_totals 
    join prod_repl.dashboards.units_derived pub on sub_totals.unit_id = pub.id
    join rm_platform_staging.prod_sync.date_pricings dp on sub_totals.unit_id = dp.unit_id and  sub_totals.target_date = dp.price_dt
    join rm_platform_staging.rm_platform.unit_occupancy_calendar uoc on uoc.unit_id=sub_totals.unit_id and uoc.target_date=sub_totals.target_date
    )
    ''')
    print("staging table populated for 3 miles distance threshold...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit_1000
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
    ''')
    print("staging table populated for 1000 miles distance threshold...")

    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set_per_unit
    (
    select
        unit_id,
        internal_ref,
        target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit_0_2
    UNION ALL
    select
        unit_id,
        internal_ref,
        target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit_0_3
    UNION ALL
    select
        unit_id,
        internal_ref,
        target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit_0_5
    UNION ALL
    select
        unit_id,
        internal_ref,
        target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit_0_75
    UNION ALL
    select
        unit_id,
        internal_ref,
        target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit_1
    UNION ALL
    select
        unit_id,
        internal_ref,
        target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit_3
    UNION ALL
    select
        unit_id,
        internal_ref,
        target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit_1000    
    )
    ''')

    print("consolidated staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit where 1=1;    
    ''')

    print("inserting records from consolidated staging table to rm_platform_staging.rm_platform.aggregated_comp_set_per_unit ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.aggregated_comp_set_per_unit
    (
    select
        unit_id,
        internal_ref,
        to_date(to_date(target_date)::timestamp_ntz) as target_date,
        occupancy_rate,
        average_daily_rate,
        available_adr,
        currency,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        unit_price,
        unit_occupancy,
        unit_availability,
        comp_count,
        distance_miles
    from dwh.staging.aggregated_comp_set_per_unit
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.aggregated_comp_set_per_unit ...")

    print("deleting staging tables...")
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit_0_2 where 1=1;
    ''')
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit_0_3 where 1=1;
    ''')
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit_0_5 where 1=1;
    ''')
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit_0_75 where 1=1;
    ''')
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit_1 where 1=1;
    ''')
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit_3 where 1=1;
    ''')
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit_1000 where 1=1;
    ''')
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set_per_unit where 1=1;
    ''')
    print("all staging tables truncated...")

print("completed rm_platform_staging.rm_platform.aggregated_comp_set_per_unit update")