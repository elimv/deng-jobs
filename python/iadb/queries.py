import os
from typing import Callable, Dict

ENVIRONMENT_TO_DATABASE = {"dev": "DWH", "prod": "prod_repl"}
QUERIES: Dict[str, Callable[..., str]] = {}


def get_query(query_name: str) -> str:
    configurations = _get_configurations()
    try:
        query_getter = QUERIES[query_name]
    except KeyError as exc:
        raise ValueError(f"No query registered with the name '{query_name}'!") from exc
    query = query_getter(**configurations)
    return query


def _get_configurations() -> Dict[str, str]:
    environment = os.environ["CONFIG_ENV"]
    database = ENVIRONMENT_TO_DATABASE[environment]
    configurations = {"database": database, "environment": environment}
    return configurations


def register_query(query_name: str):
    def wrapper(func: Callable[..., str]) -> Callable[..., str]:
        QUERIES[query_name] = func
        return func

    return wrapper


@register_query("sonder unit monthly performance")
def get_sonder_unit_monthly_performance_query(**configurations: str) -> str:
    query = f"""
    WITH month_dates AS (
        SELECT DISTINCT
            month_start_date
        FROM {configurations["database"]}.core_data_models.dim_date
        ORDER BY month_start_date
    ),
    unit_date_windows AS (
        SELECT
            units.id AS unit_id
            , units.availability_start_date AS first_available_day
            , LEAST(CURRENT_DATE(), DATEADD('day', -1, units.approx_dead_date)) AS most_recent_available_day
        FROM {configurations["database"]}.core_data_models.dim_unit AS units
    )
    SELECT 
        units.id AS unit_id
        , month_dates.month_start_date AS month_date
        , concat_ws('_', units.building_id, units.bedroom_count, units.sleeps) AS building_bed_sleep_id
        , units.city
        , units.bedroom_count
        , units.sleeps
        , units.availability_start_date
        -- Max date for pandas is 2262-04-11, but DB uses 3000-01-01 when dead date is not known
        -- See https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.Timestamp.max.html
        , LEAST(units.approx_dead_date, '2262-04-11') AS approx_dead_date
        , IFNULL(monthly_unit_economics.st_booked_days, 0) AS booked_days
        , IFNULL(monthly_unit_economics.st_available_days, 0) AS bookable_days
        , COALESCE(monthly_unit_economics.str_total, 0) AS str_monthly_revenue_usd
    FROM
        {configurations["database"]}.core_data_models.dim_unit AS units
        JOIN unit_date_windows
            ON units.id = unit_date_windows.unit_id
        JOIN month_dates
            ON month_dates.month_start_date
                BETWEEN DATE_TRUNC('month', unit_date_windows.first_available_day)
                    AND DATE_TRUNC('month', unit_date_windows.most_recent_available_day)
        JOIN {configurations["database"]}.core_data_models.agg_unit_economics_monthly AS monthly_unit_economics
             ON monthly_unit_economics.unit_id = units.id
                AND monthly_unit_economics.month_date = month_dates.month_start_date
    ORDER BY
        units.id, month_date ASC
    """
    return query


@register_query("market seasonality indices")
def get_market_seasonality_indices_query(**configurations: str) -> str:
    query = """
    SELECT
        city
        , br_count
        , month
        , seasonality_index
    FROM
        prod_repl.dragonfly_underwriting.seasonality_indices;
    """
    return query
