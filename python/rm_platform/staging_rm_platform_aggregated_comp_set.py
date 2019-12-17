import os
from sonder_snowflake import SonderSnowflake

RMP_STG = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database='rm_platform_staging',
                      schema='rm_platform')

count_rmp_agg_comp_set_pu = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit''')
rmp_agg_comp_set_pu_count = count_rmp_agg_comp_set_pu.fetchone()

record_count_check = rmp_agg_comp_set_pu_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.aggregated_comp_set as 
    (select * from rm_platform_staging.rm_platform.aggregated_comp_set where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.aggregated_comp_set
    (
	with comp_set_pu as 
	(
	select
		target_date,
		avg(occupancy_rate) as occupancy_rate,
		avg(average_daily_rate) as average_daily_rate,
		avg(available_adr) as available_adr,
		sum(unit_availability) as or_den,
		sum(unit_occupancy) as or_num,
		sum(unit_price*unit_availability) as adr_num,
		sum(unit_price*unit_availability*(1-unit_occupancy)) as as_adr_num,
		sum(unit_availability*(1-unit_occupancy)) as as_adr_den,
		listagg(distinct currency) as currency,
		neighborhood,
		neighborhood_id,
		city,
		city_id,
		br_count,
		count(unit_id) as unit_count,
		distance_miles
	from rm_platform_staging.rm_platform.aggregated_comp_set_per_unit
	group by 
		target_date, 
		neighborhood, 
		br_count, 
		city, 
		neighborhood_id, 
		city_id, 
		distance_miles
	)

	select
		target_date,
		occupancy_rate,
		average_daily_rate,
		available_adr,
		case when or_den > 0 then or_num/or_den else 0 end as sonder_or,
		case when or_den > 0 then adr_num/or_den else 0 end as sonder_adr,
		case when as_adr_den > 0 then as_adr_num/as_adr_den else 0 end as sonder_as_adr,
		currency,
		neighborhood,
		neighborhood_id,
		city,
		city_id,
		br_count,
		unit_count,
		distance_miles
	from comp_set_pu
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.aggregated_comp_set ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.aggregated_comp_set where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.aggregated_comp_set ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.aggregated_comp_set
    (
    select
		to_date(to_date(target_date)::timestamp_ntz) as target_date,
		occupancy_rate,
		average_daily_rate,
		available_adr,
		sonder_or,
		sonder_adr,
		sonder_as_adr,
		currency,
		neighborhood,
		neighborhood_id,
		city,
		city_id,
		br_count,
		unit_count,
		distance_miles
    from dwh.staging.aggregated_comp_set
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.aggregated_comp_set ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.aggregated_comp_set where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.aggregated_comp_set update")