    insert into {{ dwh_db  }}.staging.booking_curve_inquiries
    (
      select
            unit_id,
            pub.neighborhood,
            pro.neighborhood_id,
            pub.city,
            pro.city_id,
            pub.br_count,
            inquiries.id as inquiries_id,
            datediff('days', booked_at, check_in_dt) as days_before_start,
            datediff('days', booked_at, check_out_dt) as days_before_end
      from {{  prod_repl_db  }}.flatbook.inquiries
      join prod_repl.dashboards.units_derived pub on pub.id=unit_id
      join {{  rmp_db  }}.rm_platform.active_units using (unit_id)
      join {{  prod_repl_db  }}.flatbook.units pro on pro.id = pub.id
      where inquiries.check_in_dt >= '2017-01-01' and
            inquiries.state='booked' and
            (inquiries.type is null or inquiries.type = '')
    )