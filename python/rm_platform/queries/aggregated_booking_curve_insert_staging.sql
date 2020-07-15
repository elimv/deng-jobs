    insert into {{ dwh_db  }}.staging.aggregated_booking_curve
    (
      select
            neighborhood,
            neighborhood_id,
            city,
            city_id,
            br_count,
            dba,
            sum(booking_counter) as booking_count,
            count(*) as unit_count,
            listagg(unit_id,';') as unit_list
      from {{  rmp_db  }}.rm_platform.booking_curve_per_unit
      group by
            city,
            city_id,
            neighborhood,
            neighborhood_id,
            br_count,
            dba
    )