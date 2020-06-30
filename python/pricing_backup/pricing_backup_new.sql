insert into {{ database }}.dashboards.price_histories_new (
with most_recent_changes as
(
    select
        date_pricing_id,
        max(created_at) as created_at
    from
        {{ database }}.flatbook.date_pricing_changes
    where
    created_at < '{recorded_at}'
    group by
        date_pricing_id
),
price_histories as
(
    select
        '{recorded_at}' as recorded_at,
        to_date(recorded_at) as snapshot_date,
        to_date(price_date) as target_date,
        unit_id,
        date_pricing_id,
        price,
        created_at
    from
        {{ database }}.flatbook.date_pricing_changes
            join
        most_recent_changes
            using (date_pricing_id, created_at)
    where
        snapshot_date <= target_date
),
unit_status as
(
    select
        to_date('{recorded_at}') as snapshot_date,
        date as target_date,
        unit_id,
        date_status as status
    from
        {{ database }}.dashboards.unit_calendars
)
select
    *
from
    price_histories
        join
    unit_status
        using (snapshot_date, target_date, unit_id)
)
