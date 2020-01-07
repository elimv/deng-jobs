    insert into dwh_dev.staging.competitive_calendars
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        target_date,
        cl.report_date AS snapshot_date,
        case when status='R' then 1 else 0 end as is_occupied,
        case when status in ('R','A') then 1 else 0 end as is_available,
        price_native as price,
        coalesce(cl.currency_native, 'USD') as currency,
        'AIRBNB_AIRDNA' as comp_type,
        bedrooms as br_count,
        max_guests as sleep_count,
        status
    from rm_platform_staging.rm_platform.competitive_set cs join rm_platform_staging.rm_platform.ucid_translation using (sonder_ucid)
    join dwh.airdna.daily_calendars_new_latest cl on airdna_id is not null and airdna_id = cl.property_id
        and target_date >= current_date and datediff(day, current_date, target_date) < 366
    join dwh.airdna.daily_properties_new_latest pl on pl.property_id = cl.property_id
    )