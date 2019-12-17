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

count_rmp_competitive_set = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.competitive_set''')
rmp_competitive_set_count = count_rmp_competitive_set.fetchone()

count_rmp_ucid_translation = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.ucid_translation''')
rmp_ucid_translation_count = count_rmp_ucid_translation.fetchone()

record_count_check = airdna_properties_count[0] * airdna_calendars_count[0] * rmp_competitive_set_count[0] * rmp_ucid_translation_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.competitive_calendars as 
    (select * from rm_platform_staging.rm_platform.competitive_calendars where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.competitive_calendars
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        target_date,
        cl.report_date AS snapshot_date,
        case when status='R' then 1 else 0 end as is_occupied,
        case when status in ('R','A') then 1 else 0 end as is_available,
        price_native as price,
        coalesce(cl.currency_native, 'USD') as currency,
        'AIRBNB_AIRDNA' as comp_type,
        bedrooms as br_count,
        max_guests as sleep_count,
        status
    from rm_platform_staging.rm_platform.competitive_set cs join rm_platform_staging.rm_platform.ucid_translation using (sonder_ucid)
    join dwh.airdna.daily_calendars_new_latest cl on airdna_id is not null and airdna_id = cl.property_id
        and target_date >= current_date and datediff(day, current_date, target_date) < 366
    join dwh.airdna.daily_properties_new_latest pl on pl.property_id = cl.property_id
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.competitive_calendars ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.competitive_calendars where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.competitive_calendars ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.competitive_calendars
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        to_date(to_date(target_date)::timestamp_ntz) as target_date,
        to_date(to_date(snapshot_date)::timestamp_ntz) as snapshot_date,
        is_occupied,
        is_available,
        price,
        currency,
        comp_type,
        br_count,
        sleep_count,
        status
    from dwh.staging.competitive_calendars
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.competitive_calendars ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.competitive_calendars where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.competitive_calendars update")