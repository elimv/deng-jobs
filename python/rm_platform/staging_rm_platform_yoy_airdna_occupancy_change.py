import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_airdna_properties = RMP_STG.execute('''select count(*) as count from dwh.airdna.daily_properties_new_latest''')
airdna_properties_count = count_airdna_properties.fetchone()

count_airdna_calendars = RMP_STG.execute('''select count(*) as count from dwh.airdna.daily_calendars_new_latest''')
airdna_calendars_count = count_airdna_calendars.fetchone()

count_airdna_historic_bookings = RMP_STG.execute('''select count(*) as count from dwh.airdna.historic_bookings''')
airdna_historic_bookings_count = count_airdna_historic_bookings.fetchone()

count_airdna_prop = RMP_STG.execute('''select count(*) as count from dwh.airdna.daily_properties''')
airdna_prop_count = count_airdna_prop.fetchone()

record_count_check = airdna_properties_count[0] * airdna_calendars_count[0] * airdna_historic_bookings_count[0] * airdna_prop_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.yoy_airdna_occupancy_change as 
    (select * from rm_platform_staging.rm_platform.yoy_airdna_occupancy_change where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.yoy_airdna_occupancy_change
    (
         with this_year_otb as
         (
             select
                 target_date,
                 count(case when status in ('R') then 1 end) as reservations_OTB,
                 count(case when status in ('R', 'A') then 1 end) as bookable,
                 reservations_OTB / nullif(bookable, 0) as occ_OTB,
                 city,
                 bedrooms
             from
                 dwh.airdna.daily_calendars_new_latest C
                     join
                 dwh.airdna.daily_properties_new_latest P
                     using (property_id)
             where
             datediff(day, current_date, target_date) between 0 and 365 and
             -- Property characteristics
             (status != 'R' or booked_date is not null) and
             listing_type = 'Entire home/apt' and
             listing_title not ilike '%sonder%' and
             property_id ilike 'ab-%' and
             max_guests between (2 * bedrooms) and (2 * bedrooms + 2) and
             (minimum_stay <= 2 or minimum_stay is null) and
             average_daily_rate_native between 45 and 2000 and
             city in (
                select airdna_city_name
                from rm_platform.rm_platform.airdna_cities
                )
             group by
                 target_date,
                 city,
                 bedrooms
         ),
         last_year_otb as
         (
             select
                 dateadd(day, 364, target_date) as target_date,
                 count(case when status in ('R') and booked_date <= dateadd(day, -364, current_date) then 1 end) as reservations_OTB,
                 count(case when status in ('R', 'A') then 1 end) as bookable,
                 reservations_OTB / nullif(bookable, 0) as occ_OTB,
                 city,
                 bedrooms
             from dwh.airdna.historic_bookings H
             join dwh.airdna.daily_properties P using (property_id)
             where
             P.report_date = dateadd(day, -364, current_date) and
             datediff(day, P.report_date, H.target_date) between 0 and 365 and
             -- Property characteristics
             (status != 'R' or booked_date is not null) and
             listing_type = 'Entire home/apt' and
             listing_title not ilike '%sonder%' and
             max_guests between (2 * bedrooms) and (2 * bedrooms + 2) and
             (minimum_stay <= 2 or minimum_stay is null) and
             average_daily_rate_native between 45 and 2000 and
             city in (
                select airdna_city_name
                from rm_platform.rm_platform.airdna_cities
                )
             group by
                 target_date,
                 city,
                 bedrooms
         )
         select
             current_date as snapshot_date,
             target_date,
             city,
             bedrooms as bedroom_count,
             last_year_otb.reservations_OTB as last_year_booked_volume,
             last_year_otb.bookable as last_year_bookable_volume,
             this_year_otb.reservations_OTB as booked_volume,
             this_year_otb.bookable as bookable_volume,
             this_year_otb.occ_OTB - last_year_otb.occ_OTB as yoy_percent_change
         from this_year_otb
         join last_year_otb using (target_date, city, bedrooms)
         order by
            target_date,
            city,
            bedrooms
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.yoy_airdna_occupancy_change ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.yoy_airdna_occupancy_change where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.yoy_airdna_occupancy_change ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.yoy_airdna_occupancy_change
    (
    select
         to_date(to_date(snapshot_date)::timestamp_ntz) as snapshot_date,
         to_date(to_date(target_date)::timestamp_ntz) as target_date,
         city,
         bedroom_count,
         last_year_booked_volume,
         last_year_bookable_volume,
         booked_volume,
         bookable_volume,
         yoy_percent_change
    from dwh.staging.yoy_airdna_occupancy_change
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.yoy_airdna_occupancy_change ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.yoy_airdna_occupancy_change where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.yoy_airdna_occupancy_change update")