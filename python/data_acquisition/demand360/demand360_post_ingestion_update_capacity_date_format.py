from dengbase.util import os
from dengbase.sonder_snowflake import SonderSnowflake

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='dwh',
                      schema='demand360')

print("starting to update date format in DWH.DEMAND360.CAPACITY")
print("creating temp table with formatted date ...")
DWH.execute("""
    create or replace table dwh.staging.capacity_temp as
    (select * from dwh.demand360.capacity where 1=0);
        """)
DWH.execute("""
    insert into dwh.staging.capacity_temp
    (   select
            property_id,
            start_date,
            end_date,
            capacity,
            file_ref_datetime_str,
            dw_load_date
        from
        (
        select
         property_id,
         start_date,
         end_date,
         capacity,
         file_ref_datetime_str,
         dw_load_date,
         row_number() over (partition by property_id,start_date,end_date,capacity,file_ref_datetime_str,dw_load_date order by dw_load_date desc) as rn
        from
        (
        select
         property_id,
         case when left(to_char(start_date),2) = '00' then to_date('20'||right(to_char(start_date),8)) else to_date(to_char(start_date)) end as start_date,
         case when left(to_char(end_date),2) = '00' then to_date('20'||right(to_char(end_date),8)) else to_date(to_char(end_date)) end as end_date,
         capacity,
         file_ref_datetime_str,
         dw_load_date
        from dwh.demand360.capacity

        ) )
        where rn =1
    );""")

print("deleting records from DWH.DEMAND360.CAPACITY")
DWH.execute("""
    delete from dwh.demand360.capacity where 1=1;
        """)

print("inserting records from temp table to DWH.DEMAND360.CAPACITY")
DWH.execute("""
    insert into dwh.demand360.capacity
    (select
        property_id,
        start_date,
        end_date,
        capacity,
        file_ref_datetime_str,
        dw_load_date
     from dwh.staging.capacity_temp);
        """)
print("inserted formatted records into DWH.DEMAND360.CAPACITY")

print("deleting temp table")
DWH.execute("""
    delete from dwh.staging.capacity_temp where 1=1;
        """)
print("completed updating DWH.DEMAND360.CAPACITY")
