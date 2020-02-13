COPY (
    select
        distinct on (unit_id, price_date) '{{snapshot_date}}'::timestamp as snapshot_date, unit_id, price_date, price, 'DAILY' as resolution
    from
        date_pricing_changes
    where
        created_at <= '{{snapshot_date}}'::timestamp and price_date >= '{{snapshot_date}}'::timestamp
    ORDER BY
        unit_id, date_pricing_changes.price_date, created_at DESC
) to stdout with csv header