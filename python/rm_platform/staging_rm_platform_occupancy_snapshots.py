import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_dwh_date_util = RMP_STG.execute('''select count(*) as count from dwh.utils.dates''')
dwh_date_util_count = count_dwh_date_util.fetchone()

count_prod_sync_inquiries = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.inquiries''')
prod_sync_inquiries_count = count_prod_sync_inquiries.fetchone()

count_prod_sync_lease_inquiries = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.lease_inquiries''')
prod_sync_lease_inquiries_count = count_prod_sync_lease_inquiries.fetchone()

count_prod_sync_internal_holds = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.internal_holds''')
prod_sync_internal_holds_count = count_prod_sync_internal_holds.fetchone()

count_prod_sync_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()

count_prod_sync_cities = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.cities''')
prod_sync_cities_count = count_prod_sync_cities.fetchone()

count_rmp_active_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.active_units''')
rmp_active_units_count = count_rmp_active_units.fetchone()

record_count_check = dwh_date_util_count[0] * prod_sync_inquiries_count[0] * prod_sync_lease_inquiries_count[0] * prod_sync_internal_holds_count[0] * prod_sync_units_count[0] * prod_sync_cities_count[0] * rmp_active_units_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.occupancy_snapshots as 
    (select * from rm_platform_staging.rm_platform.occupancy_snapshots where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.occupancy_snapshots
    (
    select 
        dates.dt as target_date,
        units.unit_id,
        units.building_id,
        units.neighborhood,
        units.neighborhood_id,
        units.city,
        units.city_id,
        units.br_count,
        internal_ref,
        inquiries_id,
        internal_holds.id as internal_holds_id,
        lease_inquiries.id as lease_inquiries_id,
        case when inquiries.type in ('EmployeeInquiry', 'CorporateInquiry', 'PartnerInquiry') then 1 else 0 end as internal_inquiry,
        --Having a non null type mean it's an inquiry from a partner or an employee, so we don't count the day at all
        -- Prabal: removed NOT internal_inquiry as we should not filter availability based on it 
        case when internal_holds_id is null and lease_inquiries_id is null and 
                  dt >= availability_start_dt and internal_inquiry = 0 then 1 else 0 end as day_available,
        case when inquiries_id is not null and day_available -- TODO should we put booked status if its for internal inquiries
                then 1 else 0 end as day_booked, --This will default to 0 when no inquiries
        current_date::date as snapshot_date
    from   (select dt
            from  dwh.utils.dates
            where dt >= current_date and dt < dateadd(day, 365+15, current_date)) as dates
    cross join (select unit_id, neighborhood, neighborhood_id, building_id, city, city_id, br_count, internal_ref from rm_platform_staging.rm_platform.active_units) as units
    -- Prabal: get timezone information for different cities as it is used in a few lines below
    left join (select distinct name as city, timezone from rm_platform_staging.prod_sync.cities) as timezones using (city)
    left join (select availability_start_dt, id as unit_id from rm_platform_staging.prod_sync.units) as units_start_date using (unit_id)
    left join rm_platform_staging.prod_sync.lease_inquiries on lease_inquiries.unit_id = units.unit_id and start_dt <= dates.dt and end_dt > dates.dt and lease_inquiries.state in ('completed', 'rented') and to_date(lease_inquiries.created_at::timestamp_ntz) <= current_date
    left join rm_platform_staging.prod_sync.internal_holds on internal_holds.unit_id = units.unit_id and to_date(internal_holds.created_at::timestamp_ntz) <= current_date
           and start_at::date <= dates.dt 
           and (end_at::date > dates.dt or (end_at::date = dates.dt and DATE_PART('hour', end_at) >= DATE_PART('hour', CONVERT_TIMEZONE(timezone, 'UTC', (dates.dt::date || ' 16:00:00')::datetime))))
           and internal_holds.state='live'
    left join (select id as inquiries_id, unit_id, check_in_dt, check_out_dt, type from rm_platform_staging.prod_sync.inquiries where check_out_dt > current_date and state='booked' and to_date(inquiries.created_at::timestamp_ntz) <= current_date) as inquiries
           on inquiries.check_in_dt<=dates.dt and inquiries.check_out_dt>dates.dt and inquiries.unit_id = units.unit_id
    )
    ''')
    print("staging table populated...")

    print("deleting CURRENT_DATE records from rm_platform_staging.rm_platform.occupancy_snapshots ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.occupancy_snapshots where snapshot_date = current_date::date ;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.occupancy_snapshots ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.occupancy_snapshots
    (
    select
        target_date,
        unit_id,
        building_id,
        neighborhood,
        neighborhood_id,
        city,
        city_id,
        br_count,
        internal_ref,
        inquiries_id,
        internal_holds_id,
        lease_inquiries_id,
        internal_inquiry,
        day_available,
        day_booked,
        snapshot_date
    from dwh.staging.occupancy_snapshots
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.occupancy_snapshots ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.occupancy_snapshots where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.occupancy_snapshots update")