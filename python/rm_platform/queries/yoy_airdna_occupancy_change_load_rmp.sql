    insert into {{  rmp_db  }}.rm_platform.yoy_airdna_occupancy_change
    (
    select
         to_date(to_date(snapshot_date)::timestamp_ntz) as snapshot_date,
         to_date(to_date(target_date)::timestamp_ntz) as target_date,
         city,
         bedroom_count,
         last_year_booked_volume,
         last_year_bookable_volume,
         booked_volume,
         bookable_volume,
         yoy_percent_change
    from {{ dwh_db  }}.staging.yoy_airdna_occupancy_change
    );