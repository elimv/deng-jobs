import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_rmp_bc_pu = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.booking_curve_per_unit''')
rmp_bc_pu_count = count_rmp_bc_pu.fetchone()

record_count_check = rmp_bc_pu_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_booking_curve as 
    (select * from rm_platform_staging.rm_platform.aggregated_booking_curve where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.aggregated_booking_curve
    (
      select
            neighborhood,
            neighborhood_id,
            city,
            city_id,
            br_count,
            dba,
            sum(booking_counter) as booking_count,
            count(*) as unit_count,
            listagg(unit_id,';') as unit_list
      from rm_platform_staging.rm_platform.booking_curve_per_unit
      group by 
            city,
            city_id,
            neighborhood,
            neighborhood_id,
            br_count,
            dba
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.aggregated_booking_curve ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.aggregated_booking_curve where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.aggregated_booking_curve ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.aggregated_booking_curve
    (
    select
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        dba,
        booking_count,
        unit_count,
        unit_list
    from dwh.staging.aggregated_booking_curve
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.aggregated_booking_curve ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_booking_curve where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.aggregated_booking_curve update")