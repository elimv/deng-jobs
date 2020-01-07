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
    from dwh_dev.staging.aggregated_comp_set
    );