with mue_dates as (
    select distinct
        mue.unit_id
        , units_derived.approx_dead_date
        , to_date(units_derived.availability_start_dt) as availability_start_date
    from
        prod_repl.dashboards.monthly_unit_economics mue
        join prod_repl.dashboards.units_derived
            on mue.unit_id = units_derived.id
),
dim_unit_dead_date as (
    select
        id as unit_id
        , to_date(min(updated_timestamp)) as approx_dead_date
    from
        dwh.core_data_models.dim_unit
    where
        life_status = 'dead'
    group by 1
),
dim_unit_availability as (
    select distinct
        dim_unit.id as unit_id
        , to_date(availability_start_date) as availability_start_date
    from
        dwh.core_data_models.dim_unit
        join (select id, max(updated_timestamp) as max_updated_at from dwh.core_data_models.dim_unit group by 1) max_update
            on dim_unit.id = max_update.id
            and dim_unit.updated_timestamp = max_update.max_updated_at
),
conservative_dates as (
    select
        units.id as unit_id
        , least(mue_dates.approx_dead_date, 
            dim_unit_dead_date.approx_dead_date) as approx_dead_date
        , greatest(mue_dates.availability_start_date, 
            dim_unit_availability.availability_start_date) as availability_start_date
    from
        prod_repl.flatbook.units
        LEFT JOIN mue_dates
            ON units.id = mue_dates.unit_id
        LEFT JOIN dim_unit_availability
            ON units.id = dim_unit_availability.unit_id
        LEFT JOIN dim_unit_dead_date
            ON units.id = dim_unit_dead_date.unit_id
)
SELECT 
    mue.unit_id
    , to_date(mue.month_date) as month_date
    , concat(TO_VARCHAR(flatbook_units.building_id), '_', 
        TO_VARCHAR(units.br_count), '_', TO_VARCHAR(flatbook_units.sleeps)) as building_bed_sleep_id
    , units.city
    , units.br_count
    , flatbook_units.sleeps
    , conservative_dates.availability_start_date
    , ifnull(conservative_dates.approx_dead_date, '2099-12-31') as approx_dead_date
    , units.currency as currency
    , ifnull(mue.st_booked_days, 0) as booked_days
    , ifnull(mue.st_available_days, 0) as bookable_days
    , COALESCE(mue.total_rev, 0) - COALESCE(mue.ltr, 0) AS str_monthly_revenue_usd
    , ifnull(
        CASE 
            WHEN units.currency = 'USD' THEN str_monthly_revenue_usd
            ELSE str_monthly_revenue_usd / exchange.rate
            END 
        , 0) AS str_monthly_revenue_native
FROM 
    prod_repl.dashboards.monthly_unit_economics mue
    LEFT JOIN prod_repl.dashboards.units_derived units
        ON mue.unit_id = units.id
    LEFT JOIN prod_repl.dashboards.currency_exchange_monthly exchange 
        ON units.currency = exchange.target
        AND mue.month_date = exchange.dt
        AND exchange.target != 'USD'
    JOIN prod_repl.flatbook.units flatbook_units
        ON units.id = flatbook_units.id
    left join conservative_dates
        on units.id = conservative_dates.unit_id
WHERE
    mue.month_date < date_trunc('month', CURRENT_DATE())
    and (
        (units.currency = 'USD' and exchange.target is null) 
        or (exchange.target is not null)
    )