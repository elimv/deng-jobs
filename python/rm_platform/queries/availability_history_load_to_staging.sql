COPY (
    WITH dates as (
        SELECT generate_series(current_date, current_date + INTERVAL '365 day', '1 day')::date AS dt
    ),
    unit_dates as (
        SELECT *
        FROM dates
        CROSS JOIN
            (SELECT units.id as unit_id, units.life_status, units.availability_start_dt, units.availability_end_dt FROM units) as units
    ),
    booked_inquiries as (
        SELECT distinct on (unit_dates.dt, unit_dates.unit_id) unit_dates.dt, unit_dates.unit_id, inquiries.id as inquiry_id, inquiries.type as inquiry_type
        FROM unit_dates
        JOIN inquiries
            ON (inquiries.check_in_dt <= unit_dates.dt AND inquiries.check_out_dt > unit_dates.dt AND inquiries.status = 'booked' AND inquiries.unit_id = unit_dates.unit_id)
        WHERE inquiries.created_at <= '{{snapshot_date}}'
        ORDER BY unit_dates.dt, unit_dates.unit_id, inquiries.updated_at DESC
    ),
    internal_holds as (
        SELECT distinct on (unit_dates.dt, unit_dates.unit_id) unit_dates.dt, unit_dates.unit_id, internal_holds.id as internal_hold_id
        FROM unit_dates
        JOIN internal_holds
            ON (internal_holds.start_at <= unit_dates.dt AND internal_holds.end_at > unit_dates.dt AND internal_holds.unit_id = unit_dates.unit_id)
        WHERE internal_holds.created_at <= '{{snapshot_date}}'
        ORDER BY unit_dates.dt, unit_dates.unit_id, internal_holds.updated_at DESC
    ),
    lease_inquiries as (
        SELECT distinct on (unit_dates.dt, unit_dates.unit_id) unit_dates.dt, unit_dates.unit_id, lease_inquiries.id as lease_inquiry_id
        FROM unit_dates
        JOIN lease_inquiries
            ON (lease_inquiries.start_dt <= unit_dates.dt AND lease_inquiries.end_dt > unit_dates.dt AND lease_inquiries.unit_id = unit_dates.unit_id)
        WHERE lease_inquiries.created_at <= '{{snapshot_date}}'
        ORDER BY unit_dates.dt, unit_dates.unit_id, lease_inquiries.updated_at DESC
    )
    SELECT
        '{{snapshot_date}}'::timestamp as snapshot_date,
        unit_dates.unit_id as unit_id,
        unit_dates.dt as target_date,
        CASE
            WHEN
                unit_dates.dt < unit_dates.availability_start_dt THEN 'BLOCKED'
            WHEN
                unit_dates.life_status = 'dead' AND unit_dates.dt > unit_dates.availability_end_dt THEN 'BLOCKED'
            WHEN
                internal_holds.internal_hold_id IS NOT NULL THEN 'BLOCKED'
            WHEN
                -- Employee/Partner Booking
                booked_inquiries.inquiry_id IS NOT NULL AND booked_inquiries.inquiry_type IS NOT NULL THEN 'BLOCKED'
            WHEN
                booked_inquiries.inquiry_id IS NOT NULL AND booked_inquiries.inquiry_type IS NULL THEN 'BOOKED'
            WHEN
                lease_inquiries.lease_inquiry_id IS NOT NULL THEN 'BOOKED'
        ELSE 'AVAILABLE' END as availability_status,
        'DAILY' as resolution
    FROM unit_dates
    LEFT JOIN booked_inquiries
        ON unit_dates.dt = booked_inquiries.dt and unit_dates.unit_id = booked_inquiries.unit_id
    LEFT JOIN internal_holds
        ON unit_dates.dt = internal_holds.dt and unit_dates.unit_id = internal_holds.unit_id
    LEFT JOIN lease_inquiries
        ON unit_dates.dt = lease_inquiries.dt and unit_dates.unit_id = lease_inquiries.unit_id
) to stdout with csv header