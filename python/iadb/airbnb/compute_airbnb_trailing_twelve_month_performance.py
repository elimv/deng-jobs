import click
import datetime
import pandas as pd
from dateutil.relativedelta import relativedelta
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Dict

from python.iadb.utils import get_sonder_snowflake_connection, load_configurations

CONFIGURATION_PATH = (
    Path(__file__).parent
    / "compute_airbnb_trailing_twelve_month_performance_data_configurations.yaml"
)


def compute_airbnb_performance(configurations: Dict[str, Any]) -> pd.DataFrame:
    # ## Parameters
    as_of_month = "2020-10-01"
    # createdon = date.today()  # datetime.now(tz=pytz.utc)

    # _ Loop for all cities
    for city in configurations["cities"]:
        print(f"Creating airbnb forecasting table for city: {city}")
        sonder_snowflake = get_sonder_snowflake_connection()

        try:
            ttm_performance = get_airbnb_ttm_performance(as_of_month, city, sonder_snowflake)
            properties = get_airbnb_property_details(as_of_month, city, sonder_snowflake)
            trulia_neighborhoods = get_trulia_neighborhood_data(city, sonder_snowflake)
            walk_scores = get_walkscore_data(sonder_snowflake)
        finally:
            sonder_snowflake.close()

        # - Merge properties with ttm performance
        full_df = properties.merge(ttm_performance, on="property_id", how="inner")
        full_df_with_trulia = full_df.merge(trulia_neighborhoods, on="property_id", how="left")
        full_df_with_trulia_and_walk_scores = full_df_with_trulia.merge(
            walk_scores, on="property_id", how="left"
        )

        # Assign load datetime
        # full_df["createdon"] = createdon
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


def get_airbnb_ttm_performance(
    as_of_month: str, city: str, sonder_snowflake: SonderSnowflake
) -> pd.DataFrame:
    query_ttm_performance = f"""
        with monthlyperformance_dedup as (
            SELECT row_number() 
                  OVER (PARTITION BY PROPERTY_ID, REPORTING_MONTH ORDER BY SNAPSHOT_DATE) AS rownumber
                  , *
                  FROM dwh.airdna.monthly_performance_new_latest
                  WHERE city = '{city}'
        ) 
        -- removes duplicates by selecting airdna data where rownumber = 1
        ,monthlyperformance as (
                  select property_id
                  , reporting_month
                  , month(reporting_month) as x_month
                  , max(reporting_month)
                       OVER (PARTITION BY property_id) AS maxreportdate
                  -- max report date is most recent reporting month for by property level
                  , ADD_MONTHS(maxreportdate, -11) AS minreportdate
                  , bedrooms
                  , number_of_reservations
                  , city
                  , coalesce(revenue_native, 0) as revenue_native
                  , reservation_days
                  , available_days
                  , blocked_days
                  , (COALESCE(reservation_days,0) + COALESCE(available_days,0)) AS bookable_days
                  , DATEDIFF(month
                            , (MIN(reporting_month) OVER (PARTITION BY PROPERTY_ID))
                            , maxreportdate) AS lifetime_months_live
                  FROM monthlyperformance_dedup
                  WHERE REPORTING_MONTH <= '{as_of_month}'
                  -- Limiting data up until the end of July due to airdna data unreliabilty
                  AND rownumber = 1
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
                ON p.CITY = s.CITY  and p.x_month = s.month and p.bedrooms = s.BR_COUNT
                -- might revise to group br_count 4-6
                WHERE p.reporting_month <= maxreportdate
                AND   p.reporting_month >= minreportdate
        )
        , monthlyperformancefiltered as (
               SELECT *
               , SUM(
               CASE WHEN (BOOKABLE_DAYS > 7 AND ttm_bookable_days < 300)
               THEN 1
               ELSE NULL
               END)
               OVER (PARTITION BY PROPERTY_ID) AS ADJUSTED_TTM_REPORTING_MONTHS
               FROM ttm_bookable_days
        )
        , adjrevparmonthly as (
              SELECT PROPERTY_ID
             , case 
                when (BOOKABLE_DAYS > 7 AND ttm_bookable_days < 300)
                -- backtest with 300, 320
                then ((revenue_native/seasonality_index)/bookable_days)
                ELSE null
                END AS AdjustedRevPAR
              FROM
              monthlyperformancefiltered
          -- increase to 10, 12, 15 for backtest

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
              , COUNT(X_MONTH) AS TTM_REPORTING_MONTHS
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
    configurations = load_configurations(CONFIGURATION_PATH)

    airbnb_performance = compute_airbnb_performance(configurations=configurations)

    logger.info("Saving airbnb performance")
    airbnb_performance.to_csv(save_filename, index=False)


if __name__ == "__main__":
    main()
