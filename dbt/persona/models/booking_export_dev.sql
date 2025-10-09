 {{ config(materialized='table') }}
 
 WITH persona_ml AS (
  WITH id_mapping AS (
    SELECT
      pi.persona_inquiry_id
      , pi.id
      , pc.persona_account_id
      , ra.subject_id AS reservation_id
      , pi.created_at
      , ra.risk_report_id
      , ra.id AS risk_analysis_id
      , trust_and_safety_state
    FROM
      prod_repl.hodor_public.persona_inquiry AS pi
    JOIN
      prod_repl.hodor_public.persona_check AS pc
      ON pi.persona_check_id = pc.id
    JOIN
      prod_repl.hodor_public.verification_processes AS vp
      ON pc.verification_process_id = vp.id
    JOIN
      prod_repl.hodor_public.risk_analyses AS ra
      ON vp.risk_analysis_id = ra.id
    QUALIFY ROW_NUMBER() OVER (
      PARTITION BY pc.persona_account_id
      ORDER BY
        pi.created_at DESC
    ) = 1
  )

  , persona_transactions AS (
    SELECT DISTINCT persona_inquiry_id
    FROM
      prod_repl.hodor_public.persona_transactions
  )

  , raw_flags AS (
    SELECT
      risk_report_id
      , LISTAGG(category, ' | ') WITHIN GROUP (
        ORDER BY
          category
      ) AS flags
    FROM
      prod_repl.hodor_public.risk_factors
    WHERE
      1 = 1
      AND flagged = TRUE
    GROUP BY
      1
  )

  , ts_flags AS (
    SELECT
      im.reservation_id
      , im.persona_account_id
      , im.risk_report_id
      , rf.flags
      , im.risk_analysis_id
      , im.trust_and_safety_state
      , im.persona_inquiry_id
      , im.id
    FROM
      id_mapping AS im
    LEFT JOIN raw_flags AS rf ON rf.risk_report_id = im.risk_report_id
  )

  , stays_data AS (
    SELECT
      b.account_id
      , CASE
        WHEN b.booking_engine_source = 'OPERA'
          THEN b.external_confirmation_code
        WHEN b.booking_engine_source = 'FLATBOOK' THEN b.external_booking_id
      END AS source_res_id
      , ROW_NUMBER() OVER (
        PARTITION BY b.account_id
        ORDER BY
          b.booked_at
      ) AS stay_number
      , stay_number - 1 AS previous_booked_stays
    FROM
      prod_repl.hodor_public.booking AS b
    WHERE
      1 = 1
      AND b.booking_status = 'ACTIVE'
  )

  , paid_invoices AS (
    SELECT
      id
      , created_at
      , updated_at
      , state
      , subject_type
      , subject_id
      , 'receivable' AS invoice_type
    FROM
      prod_repl.flatbook.revenue_receivable_invoices
    WHERE
      _fivetran_deleted <> TRUE
      AND state = 'paid'
    UNION ALL
    SELECT
      id
      , created_at
      , updated_at
      , state
      , subject_type
      , subject_id
      , 'payable' AS invoice_type
    FROM
      prod_repl.flatbook.revenue_payable_invoices
    WHERE
      _fivetran_deleted <> TRUE
      AND state = 'paid'
  )

  , revenue_payment_invoices AS (
    SELECT
      *
      , CASE
        WHEN invoice_type = 'Revenue::ReceivableInvoice' THEN 'receivable'
        WHEN invoice_type = 'Revenue::PayableInvoice' THEN 'payable'
        ELSE 'this should not happen'
      END AS invoice_type_adj
    FROM
      prod_repl.flatbook.revenue_payment_invoices
    WHERE
      DATE(created_at) >= '2022-01-01'
  )

  , joined_invoices AS (
    SELECT DISTINCT
      rpi.payment_id
      -- invoice_id
      -- rpi.invoice_type
      , subject_type
      , subject_id
    FROM
      revenue_payment_invoices AS rpi
    LEFT JOIN paid_invoices
      AS i ON i.id = rpi.invoice_id
    AND i.invoice_type = rpi.invoice_type_adj
  )

  , flatbook_stripe_first_risk_scores AS (
    SELECT
      a.parent_inquiry_id
      , (metadata:risk_score)::int AS stripe_risk_score
    FROM
      prod_repl.flatbook.revenue_payments AS p
    LEFT JOIN joined_invoices AS ji ON ji.payment_id = p.id
    LEFT JOIN prod_repl.core_data_models.fact_inquiry_adjustment AS a
      ON
        a.inquiry_id = ji.subject_id
        AND a.table_source = 'inquiries'
    WHERE
      p._fivetran_deleted <> TRUE
      AND ji.subject_type = 'Inquiry' QUALIFY ROW_NUMBER() OVER (
      PARTITION BY parent_inquiry_id
      ORDER BY
        created_at
    ) = 1
  )

  , chargebud_stripe_first_risk_scores AS (
    SELECT
      id
      , created_at
      , PARSE_JSON(payload):charges:data[0]:outcome:risk_score::int
        AS risk_score
      , PARSE_JSON(payload):charges:data[0]:metadata:inquiry_id::string
        AS inquiry_id
    FROM
      prod_repl.chargebud_public.charge
    WHERE
      type = 'Stripe'
    HAVING
      inquiry_id IS NOT NULL QUALIFY -- get first risk score
      ROW_NUMBER() OVER (
        PARTITION BY inquiry_id
        ORDER BY
          created_at
      ) = 1
  )

  , hodor_and_reservation_joined as (
  SELECT
    bookings.*
    , reservation.source_reservation_id
    , reservation.reservation_unique_key
    , reservation.marsha_confirmation_number
    , reservation.table_source
    , reservation.city_name
    , reservation.property_code
    , reservation.room_type_code
    , reservation.cancelled_date
    , reservation.reservation_state
  FROM prod_repl.hodor_public.booking AS bookings
  INNER JOIN core_data_models.common.fact_reservation_revenue_dev AS reservation
    ON bookings.external_confirmation_code = reservation.reservation_unique_key
  WHERE bookings.booking_engine_source = 'OPERA' AND bookings.external_confirmation_code LIKE '%-%'

  UNION ALL 
  
  SELECT
    bookings.*
    , reservation.source_reservation_id
    , reservation.reservation_unique_key
    , reservation.marsha_confirmation_number
    , reservation.table_source
    , reservation.city_name
    , reservation.property_code
    , reservation.room_type_code
    , reservation.cancelled_date
    , reservation.reservation_state
  FROM prod_repl.hodor_public.booking AS bookings
  INNER JOIN core_data_models.common.fact_reservation_revenue_dev AS reservation
    ON bookings.external_confirmation_code = reservation.marsha_confirmation_number
  WHERE bookings.booking_engine_source = 'OPERA' AND bookings.external_confirmation_code NOT LIKE '%-%'
  
  UNION ALL 

  SELECT
    bookings.*
    , reservation.source_reservation_id
    , reservation.reservation_unique_key
    , reservation.marsha_confirmation_number
    , reservation.table_source
    , reservation.city_name
    , reservation.property_code
    , reservation.room_type_code
    , reservation.cancelled_date
    , reservation.reservation_state
  FROM prod_repl.hodor_public.booking AS bookings
  INNER JOIN core_data_models.common.fact_reservation_revenue_dev AS reservation
    ON bookings.external_booking_id = reservation.source_reservation_id
  WHERE bookings.booking_engine_source = 'FLATBOOK'  
)

  SELECT
     hr.id AS booking_id
    , hr.check_in_date
    , hr.check_out_date
    , hr.booked_at AS booked_at_utc
    , p.timezone
    , CONVERT_TIMEZONE('UTC', p.timezone, hr.booked_at) AS booked_at_local
    , DAYOFWEEK(booked_at_local) AS booked_day_of_week
    , REPLACE(
      LOWER(
        COALESCE(hr.booking_channel, hr.booking_channel)
      )
      , '.com'
      , ''
    ) AS rental_site_name
    , hr.risk_analysis_id
    -- , b.account_id
    , hr.external_booking_id
    , ts.persona_inquiry_id
    , hr.city_name AS city
    , rt.sleeps
    , rt.bedroom_count
    , a.id AS account_id
    , a.external_account_id AS guest_account_id
    , ts.trust_and_safety_state
    , gp.date_of_birth
    , DATEDIFF(YEAR, gp.date_of_birth, hr.check_in_date) - CASE
      WHEN
        DATEADD(
          YEAR
          , DATEDIFF(YEAR, gp.date_of_birth, hr.check_in_date)
          , gp.date_of_birth
        )
        > hr.check_in_date
        THEN 1
      ELSE 0
    END AS age_at_check_in
    , gp.guest_type
    , CASE
      WHEN
        frs.stripe_risk_score < 0
        -- only flatbook scores outside the 0-100 range, chargebud is always within
        OR frs.stripe_risk_score > 100 THEN NULL
      -- use flatbook score if we have it, otherwise use chargebud info
      ELSE COALESCE(frs.stripe_risk_score, crs.risk_score)
    END AS stripe_risk_score
    , LOWER(ts.flags) AS ts_flags
    , sd.previous_booked_stays
  FROM
    ts_flags ts
  INNER JOIN hodor_and_reservation_joined as hr
    ON ts.risk_analysis_id = hr.risk_analysis_id
  LEFT JOIN stays_data sd
    ON
      sd.source_res_id::string = CASE
        WHEN hr.booking_engine_source = 'OPERA' THEN hr.external_confirmation_code::string
        WHEN hr.booking_engine_source = 'FLATBOOK'
          THEN hr.external_booking_id::string
      END
  LEFT JOIN flatbook_stripe_first_risk_scores AS frs
    ON CASE
      WHEN hr.booking_engine_source = 'OPERA' THEN hr.external_confirmation_code::string
      WHEN hr.booking_engine_source = 'FLATBOOK'
        THEN hr.external_booking_id::string
    END = frs.parent_inquiry_id::string
  LEFT JOIN chargebud_stripe_first_risk_scores AS crs
    ON
      crs.inquiry_id::string = CASE
        WHEN hr.booking_engine_source = 'OPERA' THEN hr.external_confirmation_code::string
        WHEN hr.booking_engine_source = 'FLATBOOK'
          THEN hr.external_booking_id::string
      END
  LEFT JOIN core_data_models.common.dim_property p ON hr.property_code = p.property_code
  LEFT JOIN
    core_data_models.common.dim_room_type rt
    ON hr.room_type_code = rt.room_type_code AND hr.property_code = rt.property_code
  LEFT JOIN prod_repl.hodor_public.account a ON a.id = hr.account_id
  LEFT JOIN prod_repl.hodor_public.guest_profile gp ON gp.account_id = a.id
  WHERE
    1 = 1
    AND LOWER(ts.trust_and_safety_state) = 'verification_needs_review'
    AND hr.cancelled_date IS NULL
    AND hr.reservation_state NOT IN ('inquiry', 'dead')
    AND LOWER(hr.city_name) NOT IN (
      'amsterdam'
      , 'rome'
      , 'venice'
      , 'milan'
      , 'nice'
      , 'madrid'
      , 'barcelona'
      , 'paris'
    )
    AND NOT LOWER(ts.flags) ILIKE ANY (
      '%require_chekin%'
      , '%background_check_required%'
      , '%require_manual_idv%'
    )
    AND hr.check_in_date > DATEADD(DAY, 1, CURRENT_DATE())
    AND NOT (
      LOWER(ts.flags) ILIKE '%long_booking%'
      AND (
        LOWER(hr.booking_channel) ILIKE '%sonder direct%'
        OR LOWER(hr.booking_channel) ILIKE '%sonder website%'
      )
    )
    AND NOT hr.booked_at >= DATEADD(HOUR, -24, CURRENT_TIMESTAMP())
    AND NOT LOWER(ts.flags) ILIKE ANY (
      '%rejected_account%'
      , '%banned_name%'
      , '%banned_phone%'
      , '%banned_email%'
    )
    AND DATE(hr.check_in_date) > CURRENT_DATE()
    AND NOT ts.id IN (
      SELECT persona_inquiry_id
      FROM
        persona_transactions
    ) 
    QUALIFY
    COUNT(*) OVER (PARTITION BY a.external_account_id) = 1
)

SELECT
  persona_inquiry_id
  , external_booking_id
  , booked_day_of_week
  , rental_site_name
  , city
  , sleeps
  , bedroom_count
  , guest_account_id
  , date_of_birth
  , age_at_check_in
  , stripe_risk_score
  , ts_flags
  , previous_booked_stays
FROM
  persona_ml
WHERE
  bedroom_count IS NOT NULL
  AND booked_day_of_week IS NOT NULL
  AND sleeps IS NOT NULL
  AND previous_booked_stays IS NOT NULL
