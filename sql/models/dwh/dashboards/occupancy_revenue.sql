with  adr_occ_rev AS (
         SELECT units_1.id AS unit_id,
            dates.date,
            'available_days'::text AS category,
            0 AS amount
           FROM ( {{source('prod_repl', 'dates') }}
             CROSS JOIN {{ source('prod_repl', 'units') }} units_1)
          WHERE ((dates.date >= (units_1.bookable_at)::date) AND (dates.date <= units_1.availability_end_dt))
          GROUP BY units_1.id, dates.date, 0::integer
         HAVING ((dates.date >= '2014-01-01'::date) AND (dates.date <= max(units_1.availability_end_dt)))
        UNION ALL
         SELECT let_entries.unit_id,
            dates.date,
            'st_booked'::text AS category,
            let_entries.amount
           FROM ((( {{source('prod_repl', 'dates') }}
             LEFT JOIN {{ source('prod_repl', 'let_entries') }} ON ((let_entries.date = dates.date)))
             LEFT JOIN {{ source('prod_repl', 'units') }} units_1 ON ((units_1.id = let_entries.unit_id)))
             LEFT JOIN {{ source('prod_repl', 'inquiries') }} ON ((inquiries.id = let_entries.inquiry_id)))
          WHERE let_entries.subcategory = 'short term' AND (inquiries.type IS NULL OR inquiries.type = '') AND (dates.date >= (units_1.bookable_at)::date) AND (dates.date <= units_1.availability_end_dt) AND (dates.date >= inquiries.check_in_dt) AND (dates.date < inquiries.check_out_dt)
        UNION ALL
         SELECT units_1.id,
            dates.date,
            'lt_booked'::text AS category,
            (lease_inquiries.rent_paid / 30.5) AS amount
           FROM (( {{source('prod_repl', 'dates') }}
             CROSS JOIN {{ source('prod_repl', 'units') }} units_1)
             JOIN {{ source('prod_repl', 'lease_inquiries') }} ON ((lease_inquiries.unit_id = units_1.id)))
          WHERE dates.date >= lease_inquiries.start_dt AND dates.date <= DATEADD(Day ,-1,lease_inquiries.end_dt) AND (lease_inquiries.state in ('completed', 'rented')) AND (dates.date >= (units_1.bookable_at)::date) AND (dates.date <= units_1.availability_end_dt)
        UNION ALL
         SELECT let_entries.unit_id,
            dates.date,
            'lt_booked'::text AS category,
            let_entries.amount
           FROM ((( {{source('prod_repl', 'dates') }}
             LEFT JOIN {{ source('prod_repl', 'let_entries') }} ON ((let_entries.date = dates.date)))
             LEFT JOIN {{ source('prod_repl', 'units') }} units_1 ON ((units_1.id = let_entries.unit_id)))
             LEFT JOIN {{ source('prod_repl', 'inquiries') }} ON ((inquiries.id = let_entries.inquiry_id)))
          WHERE (let_entries.subcategory = 'corporate' AND inquiries.type = 'CorporateInquiry' AND ((dates.date >= (units_1.bookable_at)::date) AND (dates.date <= units_1.availability_end_dt)) AND ((dates.date >= inquiries.check_in_dt) AND (dates.date < inquiries.check_out_dt)))
        UNION ALL
         SELECT let_entries.unit_id,
            dates.date,
            'Partner'::text AS category,
            let_entries.amount
           FROM ((( {{source('prod_repl', 'dates') }}
             LEFT JOIN {{ source('prod_repl', 'let_entries') }} ON ((let_entries.date = dates.date)))
             LEFT JOIN {{ source('prod_repl', 'units') }} units_1 ON ((units_1.id = let_entries.unit_id)))
             LEFT JOIN {{ source('prod_repl', 'inquiries') }} ON ((inquiries.id = let_entries.inquiry_id)))
          WHERE (let_entries.subcategory = 'short term' AND inquiries.type = 'PartnerInquiry' AND ((dates.date >= (units_1.bookable_at)::date) AND (dates.date <= units_1.availability_end_dt)) AND ((dates.date >= inquiries.check_in_dt) AND (dates.date < inquiries.check_out_dt)))
        UNION ALL
         SELECT let_entries.unit_id,
            dates.date,
            'Employee'::text AS category,
            let_entries.amount
           FROM ((( {{source('prod_repl', 'dates') }}
             LEFT JOIN {{ source('prod_repl', 'let_entries') }} ON ((let_entries.date = dates.date)))
             LEFT JOIN {{ source('prod_repl', 'units') }} units_1 ON ((units_1.id = let_entries.unit_id)))
             LEFT JOIN {{ source('prod_repl', 'inquiries') }} ON ((inquiries.id = let_entries.inquiry_id)))
          WHERE (let_entries.subcategory = 'short term' AND inquiries.type = 'EmployeeInquiry' AND ((dates.date >= (units_1.bookable_at)::date) AND (dates.date <= units_1.availability_end_dt)) AND ((dates.date >= inquiries.check_in_dt) AND (dates.date < inquiries.check_out_dt)))
        UNION ALL
         SELECT units_1.id,
            dates.date,
            'internal_hold'::text AS category,
            0 AS amount
           FROM (( {{source('prod_repl', 'dates') }}
             CROSS JOIN {{ source('prod_repl', 'units') }} units_1)
             LEFT JOIN {{ source('prod_repl', 'internal_holds') }} ON ((internal_holds.unit_id = units_1.id)))
          WHERE ((dates.date >= (internal_holds.start_at)::date) AND (dates.date <= ((internal_holds.end_at)::date - 1)) AND ((internal_holds.state)::text = 'live'::text) AND (internal_holds.internal_hold_type_id <> 5) AND ((dates.date >= (units_1.bookable_at)::date) AND (dates.date <= units_1.availability_end_dt)))
        UNION ALL
         SELECT units_1.id,
            dates.date,
            'booked_rev_st'::text AS category,
            sum(let_entries.amount) AS amount
           FROM ((( {{source('prod_repl', 'dates') }}
             CROSS JOIN {{ source('prod_repl', 'inquiries') }})
             LEFT JOIN {{ source('prod_repl', 'units') }} units_1 ON ((units_1.id = inquiries.unit_id)))
             LEFT JOIN {{ source('prod_repl', 'let_entries') }} ON ((let_entries.inquiry_id = inquiries.id)))
          WHERE (inquiries.state in ('booked', 'completed') AND ((inquiries.booked_at)::date = dates.date) AND ((inquiries.type IS NULL) OR ((inquiries.type)::text = ''::text)) AND ((let_entries.subcategory)::text = 'short term'::text))
          GROUP BY units_1.id, dates.date
        UNION ALL
         SELECT units_1.id,
            dates.date,
            'booked_rev_lt'::text AS category,
            COALESCE(sum(((lease_inquiries.rent_paid / 30.5) * (datediff(day, lease_inquiries.start_dt, lease_inquiries.end_dt))::numeric)), (0)::numeric) AS amount
           FROM (( {{source('prod_repl', 'dates') }}
             CROSS JOIN {{ source('prod_repl', 'lease_inquiries') }})
             LEFT JOIN {{ source('prod_repl', 'units') }} units_1 ON ((units_1.id = lease_inquiries.unit_id)))
          WHERE (lease_inquiries.state in ('completed', 'rented') AND (dates.date = (lease_inquiries.created_at)::date))
          GROUP BY units_1.id, dates.date
        UNION ALL
         SELECT units_1.id,
            dates.date,
            'cancellations'::text AS category,
            COALESCE(sum(((lease_inquiries.rent_paid / 30.5) * (datediff(day, lease_inquiries.start_dt, lease_inquiries.end_dt))::numeric)), (0)::numeric) AS amount
           FROM (( {{source('prod_repl', 'dates') }}
             CROSS JOIN {{ source('prod_repl', 'lease_inquiries') }})
             LEFT JOIN {{ source('prod_repl', 'units') }} units_1 ON ((units_1.id = lease_inquiries.unit_id)))
          WHERE (lease_inquiries.state in ('completed', 'rented') AND (dates.date = (lease_inquiries.created_at)::date))
          GROUP BY units_1.id, dates.date
        ), date_booking AS (
         SELECT inquiries.unit_id,
            min(inquiries.booked_at) AS first_date_booking
           FROM {{ source('prod_repl', 'inquiries') }}
          WHERE inquiries.state in ('completed', 'booked')
          GROUP BY inquiries.unit_id
        )
 SELECT adr_occ_rev.unit_id,
    adr_occ_rev.date as dt,
    adr_occ_rev.category,
    adr_occ_rev.amount,
    date_booking.first_date_booking,
    cities.name AS city,
    units.br_count,
    units.air_conditioning,
    units.availability_start_dt,
    (units.bookable_at)::date AS bookable_at,
    date_part(month, adr_occ_rev.date) AS "month",
    date_part(year, adr_occ_rev.date) AS "year",
    date_part(week, adr_occ_rev.date) AS "week",
    to_char((adr_occ_rev.date)::timestamp with time zone, 'Mon'::text) AS month_name
   FROM (((adr_occ_rev
     LEFT JOIN {{ source('prod_repl', 'units') }} ON ((units.id = adr_occ_rev.unit_id)))
     LEFT JOIN {{ source('prod_repl', 'cities') }} ON ((cities.id = units.city_id)))
     LEFT JOIN date_booking ON ((date_booking.unit_id = adr_occ_rev.unit_id)))
