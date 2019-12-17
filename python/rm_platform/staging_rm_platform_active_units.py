import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_prod_sync_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()

count_flatbook_derived_units = RMP_STG.execute('''select count(*) as count from prod_repl.dashboards.units_derived''')
flatbook_derived_units_count = count_flatbook_derived_units.fetchone()

record_count_check = prod_sync_units_count[0] * flatbook_derived_units_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.active_units as 
    (select * from rm_platform_staging.rm_platform.active_units where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.active_units
    (
      select 
            pub.id as unit_id,
            pub.neighborhood,
            pro.neighborhood_id,
            pub.city,
            pro.city_id,
            pro.building_id,
            pub.br_count,
            pub.internal_ref,
            pub.address_adj as address,
            sha1(concat(address_adj, concat(pub.city, concat(pub.br_count, pro.sleeps)))) as location_id
      from prod_repl.dashboards.units_derived pub
      join rm_platform_staging.prod_sync.units pro using (id)
      where pub.life_status in ('complete','on_boarding')
            and pro.bookable_at is not null
            and pro.corporate_sales_booking = FALSE    
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.active_units ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.active_units where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.active_units ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.active_units
    (
    select
        unit_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        building_id,
        br_count,
        internal_ref,
        address,
        location_id
    from dwh.staging.active_units
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.active_units ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.active_units where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.active_units update")