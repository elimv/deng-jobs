import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_prod_sync_inquiries = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.inquiries''')
prod_sync_inquiries_count = count_prod_sync_inquiries.fetchone()

count_prod_sync_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()

count_rmp_active_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.active_units''')
rmp_active_units_count = count_rmp_active_units.fetchone()

record_count_check = prod_sync_inquiries_count[0] * prod_sync_units_count[0] * rmp_active_units_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.booking_curve_inquiries as 
    (select * from rm_platform_staging.rm_platform.booking_curve_inquiries where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.booking_curve_inquiries
    (
      select
            unit_id, 
            pub.neighborhood, 
            pro.neighborhood_id, 
            pub.city, 
            pro.city_id, 
            pub.br_count,
            inquiries.id as inquiries_id,
            datediff('days', booked_at, check_in_dt) as days_before_start,
            datediff('days', booked_at, check_out_dt) as days_before_end
      from rm_platform_staging.prod_sync.inquiries 
      join prod_repl.dashboards.units_derived pub on pub.id=unit_id
      join rm_platform_staging.rm_platform.active_units using (unit_id)
      join rm_platform_staging.prod_sync.units pro on pro.id = pub.id
      where inquiries.check_in_dt >= '2017-01-01' and 
            inquiries.state='booked' and 
            (inquiries.type is null or inquiries.type = '')
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.booking_curve_inquiries ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.booking_curve_inquiries where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.booking_curve_inquiries ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.booking_curve_inquiries
    (
    select
        unit_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        inquiries_id,
        days_before_start,
        days_before_end
    from dwh.staging.booking_curve_inquiries
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.booking_curve_inquiries ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.booking_curve_inquiries where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.booking_curve_inquiries update")