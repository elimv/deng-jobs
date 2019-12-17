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

count_rmp_active_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.rm_platform.active_units''')
rmp_active_units_count = count_rmp_active_units.fetchone()

count_prod_sync_units = RMP_STG.execute('''select count(*) as count from rm_platform_staging.prod_sync.units''')
prod_sync_units_count = count_prod_sync_units.fetchone()

count_flatbook_derived_units = RMP_STG.execute('''select count(*) as count from prod_repl.dashboards.units_derived''')
flatbook_derived_units_count = count_flatbook_derived_units.fetchone()

record_count_check = airdna_properties_count[0] * rmp_active_units_count[0] * prod_sync_units_count[0] * flatbook_derived_units_count[0]

if record_count_check == 0:
    print("Source table blank...")
    print("Skipping table update steps...")
else:
    RMP_STG.execute('''
    create or replace table dwh.staging.competitive_set as 
    (select * from rm_platform_staging.rm_platform.competitive_set where 1=0);
    ''')
    print("staging table created...")
    RMP_STG.execute('''
    insert into dwh.staging.competitive_set
    (
    with locations_with_coo as 
		(
		select 
			avg(latitude) as lat, 
			avg(longitude) as long, 
			count(*) as unit_count, 
			listagg(distinct unit_id,';') as unit_list,
			units_derived.city, 
			address_adj as address, 
			units.br_count, 
			units.sleeps, 
			max(units_derived.currency) as currency,
			sha1(concat(address_adj, concat(units_derived.city, concat(units.br_count, units.sleeps)))) as location_id
		from rm_platform_staging.rm_platform.active_units 
		join prod_repl.dashboards.units_derived on active_units.unit_id = units_derived.id 
		join rm_platform_staging.prod_sync.units using (id)
		group by 
			units_derived.city, 
			address_adj, 
			units.br_count, 
			units.sleeps
		),

		comp_candidates as 
		(
		select *
		from (
		     select *
		            , row_number() over(partition by location_id order by distance_meters) as distance_rank
		     from (
		            select u.city
		                , unit_list
		                , location_id
		                , ltrim(pl.property_id, 'ab-') as comp_airdna_id
		                , u.br_count as unit_br_count
		                , coalesce(pl.bedrooms, 0) as comp_br_count
		                , u.sleeps as unit_sleeps
		                , pl.max_guests as comp_sleeps
		                , u.lat as unit_latitude
		                , pl.latitude as comp_latitude
		                , u.long as unit_longitude
		                , pl.longitude as comp_longitude
		                , pl.neighborhood as comp_local_area
		                --even though the udf below is created and working in snowflake, it doesn't work when run through sqlalchemy so hardcoded definition
		                --, f_great_circle_distance(u.lat, u.long, pl.latitude, pl.longitude) as distance_meters
		                ,(2 * 6373000 * ASIN(SQRT(POWER(SIN(RADIANS((pl.latitude - u.lat) / 2)),2) + COS(RADIANS(u.lat)) * COS(RADIANS(pl.latitude)) * POWER(SIN(RADIANS((pl.longitude - u.long) / 2)),2)))) as distance_meters
		            from locations_with_coo u
		            join dwh.airdna.daily_properties_new_latest pl
		            	on pl.listing_type = 'Entire home/apt'
		                and u.currency=pl.currency_native
		                and pl.minimum_stay <= 4
		                and pl.number_of_reviews > 5
		                and pl.rating_overall > 60
		                and least(coalesce(u.br_count, 0), 4) = least(coalesce(pl.bedrooms, 0), 4)
		                and abs(u.lat - pl.latitude) + abs(u.long - pl.longitude) < 1
		                and datediff(day, pl.report_date, current_date ) < 30 -- We skip dead comparables
		                and pl.amenities is not null --We skip properties without amenities informations
		                and pl.property_id like 'ab-%'
		            left join rm_platform_staging.prod_sync.units is_sonder
		            	on pl.property_id = concat('ab-',cast(is_sonder.airbnb_id as string))
		            where is_sonder.id is null
		          ) raw_distances
		      ) ranked_distances
		where distance_rank <= 100
		)

		select 
			unit_id, 
			1 as comp_weight,
		    concat('AIR_', comp_airdna_id) as sonder_ucid,
		    distance_meters,
		    distance_rank
		from comp_candidates 
		join rm_platform_staging.rm_platform.active_units using (location_id)
    )
    ''')
    print("staging table populated...")

    print("deleting records from rm_platform_staging.rm_platform.competitive_set ...")
    RMP_STG.execute('''
    delete from rm_platform_staging.rm_platform.competitive_set where 1=1;    
    ''')

    print("inserting records from staging table to rm_platform_staging.rm_platform.competitive_set ...")
    RMP_STG.execute('''
    insert into rm_platform_staging.rm_platform.competitive_set
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        distance_meters,
        distance_rank
    from dwh.staging.competitive_set
    );
    ''')

    print("records updated rm_platform_staging.rm_platform.competitive_set ...")

    print("deleting staging table...")
    RMP_STG.execute('''
    delete from dwh.staging.competitive_set where 1=1;
    ''')

print("completed rm_platform_staging.rm_platform.competitive_set update")