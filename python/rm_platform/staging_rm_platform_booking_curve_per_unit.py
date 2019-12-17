import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_dwh_dba_serie = RMP_STG.execute('''select count(*) as count from dwh.utils.dba_serie_180''')
dwh_dba_serie_count = count_dwh_dba_serie.fetchone()

count_rmp_bc_inquiries = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.booking_curve_inquiries''')
rmp_bc_inquiries_count = count_rmp_bc_inquiries.fetchone()

record_count_check = dwh_dba_serie_count[0] * rmp_bc_inquiries_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.booking_curve_per_unit as 
    (select * from rm_platform_staging.rm_platform.booking_curve_per_unit where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.booking_curve_per_unit
    (
      select
            unit_id,
            neighborhood,
            neighborhood_id,
            city,
            city_id,
            br_count,
            dba,
            sum(greatest(days_before_end - greatest(days_before_start, dba), 0)) as booking_counter
      from rm_platform_staging.rm_platform.booking_curve_inquiries 
      inner join dwh.utils.dba_serie_180 on days_before_end > dba
      group by 
            unit_id, 
            neighborhood, 
            neighborhood_id, 
            city, 
            city_id, 
            br_count, 
            dba
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.booking_curve_per_unit ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.booking_curve_per_unit where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.booking_curve_per_unit ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.booking_curve_per_unit
    (
    select
        unit_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        dba,
        booking_counter
    from dwh.staging.booking_curve_per_unit
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.booking_curve_per_unit ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.booking_curve_per_unit where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.booking_curve_per_unit update")