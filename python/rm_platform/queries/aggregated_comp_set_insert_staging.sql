    insert into {{ dwh_db  }}.staging.aggregated_comp_set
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
		substr(listagg(distinct currency),1,30) as currency,
		neighborhood,
		neighborhood_id,
		city,
		city_id,
		br_count,
		count(unit_id) as unit_count,
		distance_miles
	from {{  rmp_db  }}.rm_platform.aggregated_comp_set_per_unit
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