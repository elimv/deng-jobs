    insert into dwh_dev.staging.occupancy_snapshots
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