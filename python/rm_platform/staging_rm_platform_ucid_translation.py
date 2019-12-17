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

record_count_check = rmp_competitive_set_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.ucid_translation as 
    (select * from rm_platform_staging.rm_platform.ucid_translation where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.ucid_translation
    (
    select distinct
        sonder_ucid,
        concat('ab-',substring(sonder_ucid, 5)) as airdna_id
    from rm_platform_staging.rm_platform.competitive_set
    where sonder_ucid LIKE 'AIR_%' 
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.ucid_translation ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.ucid_translation where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.ucid_translation ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.ucid_translation
    (
    select
        sonder_ucid,
        airdna_id
    from dwh.staging.ucid_translation
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.ucid_translation ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.ucid_translation where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.ucid_translation update")