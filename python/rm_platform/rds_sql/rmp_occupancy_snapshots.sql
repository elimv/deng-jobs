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
    max(internal_holds_id) as internal_holds_id,
    lease_inquiries_id,
    internal_inquiry,
    day_available,
    case when (inquiries_id is not null or lease_inquiries_id is not null) and day_available = 1 then 1 else 0 end as day_booked,
    current_date::date as snapshot_date
from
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
    case when internal_holds_id is null and target_date >= availability_start_dt and internal_inquiry=0 then 1 else 0 end as day_available
from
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
    units.internal_ref,
    units_start_date.availability_start_dt,
    inquiries_id,
    internal_holds.id as internal_holds_id,
    lease_inquiries.id as lease_inquiries_id,
    case when inquiries.type in ('EmployeeInquiry', 'CorporateInquiry', 'PartnerInquiry') then 1 else 0 end as internal_inquiry
from   (select dt
        from  utils.dates
        where dt >= current_date and dt < cast(current_date + interval '380 day' as date)) as dates
cross join (select unit_id, neighborhood, neighborhood_id, building_id, city, city_id, br_count, internal_ref from rm_platform.active_units) as units
left join (select distinct name as city, timezone from flatbook.cities where load_date = (select max(load_date) from flatbook.cities) ) as timezones using (city)
left join (select availability_start_dt, id as unit_id from flatbook.units where load_date = (select max(load_date) from flatbook.units) ) as units_start_date using (unit_id)
left join flatbook.lease_inquiries on lease_inquiries.unit_id = units.unit_id and start_dt <= dates.dt and end_dt > dates.dt
	  and lease_inquiries.state in ('completed', 'rented')
	  and lease_inquiries.created_at::timestamp::date <= current_date
	  and lease_inquiries.load_date = (select max(load_date) from flatbook.lease_inquiries)
left join flatbook.internal_holds on internal_holds.unit_id = units.unit_id and internal_holds.created_at::timestamp::date <= current_date
       and start_at::date <= dates.dt
       and (end_at::date > dates.dt or (end_at::date = dates.dt and DATE_PART('hour', end_at) >= DATE_PART('hour', dates.dt::timestamp  AT TIME ZONE 'UTC' )))
       and internal_holds.state='live'
       and internal_holds.load_date = (select max(load_date) from flatbook.internal_holds)
left join (select id as inquiries_id, unit_id, check_in_dt, check_out_dt, type from flatbook.inquiries where load_date = (select max(load_date) from flatbook.inquiries) and check_out_dt > current_date and state='booked' and inquiries.created_at::timestamp::date <= current_date) as inquiries
       on inquiries.check_in_dt<=dates.dt and inquiries.check_out_dt>dates.dt and inquiries.unit_id = units.unit_id
) x
) y
group by 1,2,3,4,5,6,7,8,9,10,12,13,14,15


