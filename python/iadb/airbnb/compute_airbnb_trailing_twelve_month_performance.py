import click
import datetime
import pandas as pd
from dateutil.relativedelta import relativedelta
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple

from python.iadb import performance_calculation_tools as perfcalc
from python.iadb import seasonality, utils

CONFIGURATION_PATH = (
    Path(__file__).parent
    / "compute_airbnb_trailing_twelve_month_performance_data_configurations.yaml"
)


def _compute_ttm_performance(
    monthly_performance: pd.DataFrame,
    all_seasonality_indices: Dict[Tuple[str, int], Dict[int, float]],
) -> pd.DataFrame:
    all_properties = []
    for property_id, property_df in iterate_over_properties(monthly_performance):
        property_df.set_index(["property_id", "month_date"], inplace=True)

        city = property_df["city"].iloc[0]
        bedroom_count = property_df["bedroom_count"].iloc[0]
        logger.info(
            "Computing historical performance for property_id=%s (city='%s'; bedroom count=%d)",
            property_id,
            city,
            bedroom_count,
        )
        if (city, bedroom_count) not in all_seasonality_indices:
            # Skip properties for which there are no seasonality indices
            logger.warning(
                "Skipping property (ID: %s)! No seasonality indices for city='%s'; bedroom count=%d",
                property_id,
                city,
                bedroom_count,
            )
            continue
        property_seasonality_index_by_month = all_seasonality_indices[city, bedroom_count]
        property_df.rename(columns={"reservation_days": "booked_days"}, inplace=True)

        property_df["seasonality_index"] = seasonality.get_seasonality_indices(
            property_df, property_seasonality_index_by_month
        )
        official_bookable_days = perfcalc.get_official_bookable_days(property_df)
        property_df["official_bookable_days_ttm"] = utils.trailing_twelve_month(
            official_bookable_days
        )
        property_df["number_of_months_reporting_ttm"] = utils.trailing_twelve_month(
            official_bookable_days.astype(bool)
        )

        property_df["bookable_days_ttm"] = utils.trailing_twelve_month(property_df["bookable_days"])
        property_df["booked_days_ttm"] = utils.trailing_twelve_month(property_df["booked_days"])
        property_df["blocked_days_ttm"] = utils.trailing_twelve_month(property_df["blocked_days"])
        property_df["available_days_ttm"] = utils.trailing_twelve_month(
            property_df["available_days"]
        )
        property_df["number_of_reservations_ttm"] = utils.trailing_twelve_month(
            property_df["number_of_reservations"]
        )
        property_df["adjusted_revenue_local"] = perfcalc.get_deseasonalized_str_revenue(
            property_df, revenue_column_name="revenue_local"
        )
        property_df["adjusted_revenue_ttm_local"] = utils.trailing_twelve_month(
            property_df["adjusted_revenue_local"]
        )

        property_df["official_revenue_ttm_local"] = utils.trailing_twelve_month(
            official_bookable_days.astype(bool) * property_df["adjusted_revenue_local"]
        )

        property_df["adjusted_revpar_ttm_local"] = (
            property_df["official_revenue_ttm_local"] / property_df["official_bookable_days_ttm"]
        )
        property_df["occupancy_ttm"] = (
            property_df["booked_days_ttm"] / property_df["bookable_days_ttm"]
        )

        all_properties.append(property_df)

    property_performance_df = pd.concat(all_properties).reset_index()
    return property_performance_df


def iterate_over_properties(all_properties_df: pd.DataFrame) -> Iterable[Tuple[int, pd.DataFrame]]:
    """Break out each property from a dataframe containing multiple properties

    :param all_properties_df: Information for all properties
    :return: An iterable consisting of each individual property
    """
    for property_id, property_df in all_properties_df.groupby(by="property_id"):
        yield property_id, property_df


def compute_airbnb_performance_for_city(city: str, configurations: Dict[str, Any]) -> pd.DataFrame:
    as_of_month = "2020-10-01"

    print(f"Creating airbnb forecasting table for city: {city}")
    sonder_snowflake = utils.get_sonder_snowflake_connection()

    try:
        monthly_performance = get_monthly_airbnb_data(city, sonder_snowflake)
        properties = get_airbnb_property_details(as_of_month, city, sonder_snowflake)
        trulia_neighborhoods = get_trulia_neighborhood_data(city, sonder_snowflake)
        walk_scores = get_walkscore_data(sonder_snowflake)
        seasonalities_query_results = seasonality.query_seasonality_indices()
    finally:
        sonder_snowflake.close()

    all_seasonality_indices = seasonality.get_all_seasonality_indices(seasonalities_query_results)

    ttm_performance = _compute_ttm_performance(monthly_performance, all_seasonality_indices)

    full_df = properties.merge(ttm_performance, on="property_id", how="inner")
    full_df_with_trulia = full_df.merge(trulia_neighborhoods, on="property_id", how="left")
    full_df_with_trulia_and_walk_scores = full_df_with_trulia.merge(
        walk_scores, on="property_id", how="left"
    )

    full_df_with_trulia_and_walk_scores = clean_up_data(
        configurations, full_df_with_trulia_and_walk_scores
    )
    return full_df_with_trulia_and_walk_scores


def clean_up_data(configurations, full_df_with_trulia_and_walk_scores):
    full_df_with_trulia_and_walk_scores.rename(
        columns={
            "listing_url": "url",
            "ttm_number_of_months_revenue_positive": "ttm_months",
            "number_of_reviews": "reviews",
            "ttm_adr_native": "ttm_adr",
            "ttm_revenue_native": "ttm_revenue",
        },
        inplace=True,
    )
    full_df_with_trulia_and_walk_scores["restaurant_score"] = None
    full_df_with_trulia_and_walk_scores["poi_score"] = None
    full_df_with_trulia_and_walk_scores = full_df_with_trulia_and_walk_scores[
        configurations["output_columns"]
    ]
    return full_df_with_trulia_and_walk_scores


def get_walkscore_data(sonder_snowflake):
    query = f"""
        SELECT DISTINCT TO_VARCHAR(property_id) AS property_id
                      , walk_score
                      , transit AS transit_score
                      , bike_score
          FROM thirdparty.walkscore.airdna_properties_walkscores_latest
        """
    walk_scores = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    walk_scores.to_csv("walk_scores.csv")
    return walk_scores


def get_trulia_neighborhood_data(city, sonder_snowflake):
    query = f"""
        SELECT DISTINCT TO_VARCHAR(property_id) AS property_id
                      , neighborhood as trulia_neighborhood
                      , TO_VARCHAR(neighborhood_id) AS trulia_neighborhood_id
          FROM thirdparty.trulia.airdna_trulia_neighborhoods_mapping_latest
          WHERE city = '{city}'
        """
    trulia_neighborhoods = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    trulia_neighborhoods.to_csv("trulia_neighbhorhoods.csv")
    return trulia_neighborhoods


def get_airbnb_property_details(
    as_of_month: str, city: str, sonder_snowflake: SonderSnowflake
) -> pd.DataFrame:
    month_start_date = datetime.datetime.strptime(as_of_month, "%Y-%m-%d").date()
    month_end_date = month_start_date + relativedelta(months=1) + relativedelta(days=-1)
    print(f"Month start and end dates are: {month_start_date}, {month_end_date}")

    sql_query = f"""
        WITH sonder AS (
          SELECT DISTINCT airbnb_id::STRING AS property_id, TRUE AS is_sonder
            FROM prod_repl.flatbook.units
            WHERE airbnb_id IS NOT NULL
        )
        SELECT CONCAT('ab-', property.airbnb_property_id) AS property_id
             , property.listing_url
             , property.listing_title
             , property.city
             , property.property_type
             , property.listing_type
             , property.bedrooms
             , property.currency_native AS currency
             , property.max_guests AS sleeps
             , property.minimum_stay
             , TO_VARCHAR(property.zipcode) AS zipcode
             , property.neighborhood AS airdna_neighborhood
             , TO_NUMBER(property.latitude, 9, 6) AS latitude
             , TO_NUMBER(property.longitude, 9, 6) AS longitude
             , property.parsed_amenity:kitchen::BOOLEAN AS kitchen
             , property.parsed_amenity:washer::BOOLEAN AS washer
             , property.parsed_amenity:dryer::BOOLEAN AS dryer
             , property.parsed_amenity:free_parking::BOOLEAN AS free_parking
             , property.parsed_amenity:elevator::BOOLEAN AS elevator
             , property.parsed_amenity:buzzer::BOOLEAN AS buzzer
             , property.parsed_amenity:jacuzzi::BOOLEAN AS hottub
             , property.parsed_amenity:doorman::BOOLEAN AS doorman
             , property.exact_loaction AS exact_location
             , property.amenities
             , property.cleaning_fee_usd
             , property.cleaning_fee_native
             , property.number_of_reviews
             , property.superhost
             , property.rating_overall / 10.00 AS rating_overall
             , property.rating_accuracy
             , property.rating_cleanliness
             , property.rating_location
             , property.rating_value
             , property.parsed_amenity:pool::BOOLEAN AS pool
             , property.parsed_amenity:gym::BOOLEAN AS gym
             , property.parsed_amenity:internet::BOOLEAN AS internet
             , sonder.is_sonder
             , property.report_date
          FROM dwh.airdna.daily_properties_new AS property
            LEFT JOIN sonder ON property.airbnb_property_id = sonder.property_id
          WHERE sonder.is_sonder IS NULL
              AND property.city = '{city}'
              AND property.report_date BETWEEN '{month_start_date}' AND '{month_end_date}'
              AND property.property_id IS NOT NULL
          QUALIFY ROW_NUMBER() OVER (PARTITION BY property.property_id ORDER BY property.report_date DESC) = 1
          ORDER BY property.property_id, property.report_date DESC;
    """
    properties = sonder_snowflake.query_to_df(sql_query, column_name_tolower=True)
    properties.to_csv("properties.csv")

    properties["reporting_month"] = as_of_month
    properties.is_sonder = properties.is_sonder.fillna(False)
    return properties


def get_monthly_airbnb_data(city: str, sonder_snowflake: SonderSnowflake) -> pd.DataFrame:
    """Query Snowflake database for monthly performance of airbnb properties.

    :param city: Name of the city for which to get data
    :param sonder_snowflake: An SonderSnowflake object actively connected to the database
    :return: A pandas DataFrame of monthly performance for airbnb units in the requested city
    """
    query = f"""
    WITH months AS (
      SELECT DISTINCT month_start_date
        FROM prod_repl_dev.core_data_models.dim_date
    ),
    airbnb_property_start_end_dates AS (
      SELECT property_id
           , MIN(reporting_month) AS start_of_data
           , DATE_TRUNC('MONTH', ADD_MONTHS(CURRENT_DATE(), -1)) AS start_of_last_month
        FROM dwh.airdna.monthly_performance_new_latest
        WHERE property_id LIKE 'ab-%'
          AND city = '{city}'
        GROUP BY property_id
    ),  
    airbnb_property_calendar AS (
      SELECT airbnb_property_start_end_dates.property_id
           , months.month_start_date AS month_start
        FROM airbnb_property_start_end_dates
          JOIN months
               ON months.month_start_date 
                 BETWEEN airbnb_property_start_end_dates.start_of_data 
                    AND airbnb_property_start_end_dates.start_of_last_month
        ORDER BY property_id, month_start_date ASC
    )
    SELECT monthly_performance.property_id
         , monthly_performance.reporting_month AS month_date
         , monthly_performance.bedrooms AS bedroom_count
         , monthly_performance.number_of_reservations
         , monthly_performance.city
         , coalesce(monthly_performance.revenue_native, 0) AS revenue_local
         , monthly_performance.reservation_days
         , monthly_performance.available_days
         , monthly_performance.blocked_days
         , (COALESCE(monthly_performance.reservation_days, 0) +
            COALESCE(monthly_performance.available_days, 0)) AS bookable_days
         , DATEDIFF(MONTH
                  , airbnb_property_start_end_dates.start_of_data
                  , monthly_performance.reporting_month) AS lifetime_months_live
      FROM airbnb_property_calendar
        LEFT JOIN dwh.airdna.monthly_performance_new_latest AS monthly_performance
                  ON airbnb_property_calendar.property_id = monthly_performance.property_id 
                    AND airbnb_property_calendar.month_start = monthly_performance.reporting_month
        LEFT JOIN airbnb_property_start_end_dates
                  ON airbnb_property_start_end_dates.property_id = monthly_performance.property_id
      WHERE monthly_performance.property_id LIKE 'ab-%'
        AND monthly_performance.city = '{city}'
        AND monthly_performance.bedrooms IS NOT NULL
        AND monthly_performance.listing_type = 'Entire home/apt'
        QUALIFY row_number()
                  OVER (PARTITION BY
                          monthly_performance.property_id
                        , monthly_performance.reporting_month
                        ORDER BY monthly_performance.snapshot_date) = 1
    """
    property_performance_df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return property_performance_df


def get_airbnb_ttm_performance(
    as_of_month: str, city: str, sonder_snowflake: SonderSnowflake
) -> pd.DataFrame:
    query_ttm_performance = f"""
        with monthlyperformance as (
                  select property_id
                  , reporting_month
                  , max(reporting_month)
                       OVER (PARTITION BY property_id) AS maxreportdate
                  -- max report date is most recent reporting month for by property level
                  , ADD_MONTHS(maxreportdate, -11) AS minreportdate
                  , bedrooms
                  , number_of_reservations
                  , city
                  , coalesce(revenue_native, 0) as revenue_local
                  , reservation_days
                  , available_days
                  , blocked_days
                  , (COALESCE(reservation_days,0) + COALESCE(available_days,0)) AS bookable_days
                  , DATEDIFF(month
                            , (MIN(reporting_month) OVER (PARTITION BY PROPERTY_ID))
                            , maxreportdate) AS lifetime_months_live
                  FROM dwh.airdna.monthly_performance_new_latest
                  WHERE REPORTING_MONTH <= '{as_of_month}'
                    AND property_id LIKE 'ab-%'
                    AND city = '{city}'
                  -- Limiting data up until the end of July due to airdna data unreliabilty
                  QUALIFY row_number() 
                      OVER (PARTITION BY PROPERTY_ID, REPORTING_MONTH ORDER BY SNAPSHOT_DATE) = 1
        )
        , seasonality_corrected as (
        select si.month
               , case
                    when si.city='New York City' then 'New York'
                    when si.city='Washington D.C.' then 'Washington'
                    else si.city END city
               , si.br_count
               , si.seasonality_index
        from prod_repl.dragonfly_underwriting.seasonality_indices si
        where si._fivetran_deleted = False
        )

        , ttm_bookable_days as (
                SELECT p.*
                , SUM(bookable_days)
                    OVER (PARTITION BY PROPERTY_ID) AS ttm_bookable_days
                , SUM(reservation_days)
                    OVER (PARTITION BY PROPERTY_ID) AS ttm_booked_days
                , SUM(blocked_days)
                    OVER (PARTITION BY PROPERTY_ID) AS ttm_blocked_days
                , SUM(available_days)
                    OVER (PARTITION BY PROPERTY_ID) AS ttm_available_days
                , SUM(number_of_reservations)
                    OVER (PARTITION BY PROPERTY_ID) AS ttm_number_of_reservations
                -- Need to import seasonal indices for cities that don't have them, otherwise adjusted revpar will come out null
                , s.SEASONALITY_INDEX
                FROM monthlyperformance as p
                LEFT JOIN seasonality_corrected AS s
                ON p.CITY = s.CITY  and MONTH(p.reporting_month) = s.month and p.bedrooms = s.BR_COUNT
                WHERE p.reporting_month <= maxreportdate
                AND   p.reporting_month >= minreportdate
        )
        , monthlyperformancefiltered as (
               SELECT *
               , SUM(
               CASE WHEN (BOOKABLE_DAYS > 7 AND ttm_bookable_days < 300)
               THEN 1
               END)
               OVER (PARTITION BY PROPERTY_ID) AS ADJUSTED_TTM_REPORTING_MONTHS
               FROM ttm_bookable_days
        )
        , adjrevparmonthly as (
              SELECT PROPERTY_ID
             , case 
                when (BOOKABLE_DAYS > 7 AND ttm_bookable_days < 300)
                then ((revenue_native/seasonality_index)/bookable_days)
                END AS AdjustedRevPAR
              FROM
              monthlyperformancefiltered

        )
        , adjrevparttm as (
             SELECT PROPERTY_ID
             , avg(adjrevparmonthly.AdjustedRevPAR) AS seasonally_adjusted_ttm_revpar
              FROM adjrevparmonthly
              GROUP BY PROPERTY_ID
        )
              SELECT PROPERTY_ID 
              , seasonally_adjusted_ttm_revpar
              , ttm_bookable_days
              , ttm_booked_days
              , ttm_booked_days / ttm_bookable_days as ttm_occupancy
              , ttm_blocked_days
              , ttm_available_days
              , lifetime_months_live
              , ttm_number_of_reservations
              , ADJUSTED_TTM_REPORTING_MONTHS
              , sum(revenue_native) as ttm_revenue_native
              , sum(revenue_native) / NULLIF(ttm_booked_days,0) as ttm_adr_native
              , (sum(revenue_native)/ttm_bookable_days) AS ttm_revpar
              , COUNT(property_id) AS TTM_REPORTING_MONTHS
              FROM
              monthlyperformancefiltered AS mpf
              JOIN adjrevparttm
              USING (PROPERTY_ID)
              GROUP BY 1,2,3, 4,5,6,7,8,9,10
              HAVING (ttm_bookable_days >= 300 OR ADJUSTED_TTM_REPORTING_MONTHS > 0)
              AND (seasonally_adjusted_ttm_revpar > 0 OR ttm_revpar > 0);
        """
    ttm_performance = sonder_snowflake.query_to_df(query_ttm_performance, column_name_tolower=True)
    ttm_performance.to_csv("ttm_performance.csv")
    return ttm_performance


@click.command()
@click.option(
    "--save-filename",
    default=None,
    type=click.Path(writable=True, dir_okay=False),
    help="Save resulting CSV file locally with the specified file name "
    "(Default: don't save locally)",
)
def main(save_filename: str):
    configurations = utils.load_configurations(CONFIGURATION_PATH)

    all_cities = []
    for city in configurations["cities"]:
        airbnb_performance = compute_airbnb_performance_for_city(
            city, configurations=configurations
        )
        all_cities.append(airbnb_performance)

    all_airbnb_performance = pd.concat(all_cities)
    logger.info("Saving airbnb performance")
    all_airbnb_performance.to_csv(save_filename, index=False)


if __name__ == "__main__":
    main()
