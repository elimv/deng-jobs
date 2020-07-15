    insert into {{ dwh_db  }}.staging.booking_curve_per_unit
    (
      select
            unit_id,
            neighborhood,
            neighborhood_id,
            city,
            city_id,
            br_count,
            dba,
            sum(greatest(days_before_end - greatest(days_before_start, dba), 0)) as booking_counter
      from {{  rmp_db  }}.rm_platform.booking_curve_inquiries
      inner join dwh.utils.dba_serie_180 on days_before_end > dba
      group by
            unit_id,
            neighborhood,
            neighborhood_id,
            city,
            city_id,
            br_count,
            dba
    )