    insert into {{  rmp_db  }}.rm_platform.competitive_calendars
    (
    select
        unit_id,
        comp_weight,
        sonder_ucid,
        to_date(to_date(target_date)::timestamp_ntz) as target_date,
        to_date(to_date(snapshot_date)::timestamp_ntz) as snapshot_date,
        is_occupied,
        is_available,
        price,
        currency,
        comp_type,
        br_count,
        sleep_count,
        status
    from {{ dwh_db  }}.staging.competitive_calendars
    );