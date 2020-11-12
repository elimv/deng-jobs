import click
import datetime
import json
import pandas as pd
from dateutil.relativedelta import relativedelta
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path

SNOWFLAKE_CREDENTIALS_JSON = Path(__file__).parent / "credentials.json"


def compute_airbnb_performance() -> pd.DataFrame:
    CITIES = [
        # "Atlanta",
        # "Austin",
        # "Baltimore",
        # "Boise",
        # "Boston",
        # "Charleston",
        # "Chicago",
        # "Columbus",
        # "Dallas",
        # "Denver",
        # "Detroit",
        # "Fort Lauderdale",
        # "Fort Worth",
        # "Hollywood",
        # "Houston",
        # "Indianapolis",
        "Kissimmee",
        # "Los Angeles",
        # "Memphis",
        # "Miami",
        # "Miami Beach",
        # "Minneapolis",
        # "Mountain View",
        # "Nashville",
        # "New Orleans",
        # "New York",
        # "Orlando",
        # "Palm Springs",
        # "Philadelphia",
        # "Phoenix",
        # "Pittsburgh",
        # "Portland",
        # "San Antonio",
        # "San Diego",
        # "San Francisco",
        # "San Jose",
        # "Savannah",
        # "Scottsdale",
        # "Seattle",
        # "Tampa",
        # "Tempe",
        # "Washington",
        # "Toronto",
        # "Rome",
        # "Paris",
        # "London",
        # "Dublin",
        # "Montreal",
        # "Vancouver",
        # "Dubai",
    ]

    # ## Parameters
    as_of_month = "2020-10-01"
    # createdon = date.today()  # datetime.now(tz=pytz.utc)
    month_start_date = datetime.datetime.strptime(as_of_month, "%Y-%m-%d").date()
    month_end_date = month_start_date + relativedelta(months=1) + relativedelta(days=-1)
    print(f"Month start and end dates are: {month_start_date}, {month_end_date}")

    with open(SNOWFLAKE_CREDENTIALS_JSON, "r") as ff:
        snowflake_config = json.load(ff)

    SF_ACCOUNT = "yq44389.us-east-1"
    SF_USERNAME = snowflake_config["airflow_etl"]["user"]
    SF_PASSWORD = snowflake_config["airflow_etl"]["password"]
    DATABASE = "DWH"
    SCHEMA = "AIRDNA"
    PROD_ROLE = "PROD_READONLY"
    DWH_ROLE = "DWH_WRITEREAD"
    WAREHOUSE = "DATA_ETL"  # Use DATA as it is a large warehouse which means larger node cluster and runs faster

    output_col_order = [
        "property_id",
        "reporting_month",
        "url",
        "listing_title",
        "property_type",
        "city",
        "bedrooms",
        "sleeps",
        "ttm_bookable_days",
        "ttm_booked_days",
        "ttm_reporting_months",
        "ttm_occupancy",
        "ttm_revpar",
        "seasonally_adjusted_ttm_revpar",
        "ttm_revenue",
        "ttm_adr",
        "ttm_available_days",
        "ttm_blocked_days",
        "ttm_number_of_reservations",
        "trulia_neighborhood",
        "trulia_neighborhood_id",
        "longitude",
        "latitude",
        "reviews",
        "rating_overall",
        "rating_accuracy",
        "rating_cleanliness",
        "rating_location",
        "rating_value",
        "pool",
        "gym",
        "kitchen",
        "washer",
        "dryer",
        "free_parking",
        "elevator",
        "buzzer",
        "hottub",
        "internet",
        "exact_location",
        "superhost",
        "doorman",
        "walk_score",
        "transit_score",
        "bike_score",
        "restaurant_score",
        "poi_score",
        # "createdon",
        "cleaning_fee_usd",
        "cleaning_fee_native",
        "currency",
        "new_property_id",
        "zipcode",
        "property_report_date",
        "airdna_neighborhood",
        "adjusted_ttm_reporting_months",
        "lifetime_months_live",
        "minimum_stay",
        "listing_type",
    ]

    # _ Loop for all cities
    for city in CITIES:

        snowflake_obj = SonderSnowflake(
            user=SF_USERNAME,
            account=SF_ACCOUNT,
            password=SF_PASSWORD,
            database=DATABASE,
            schema=SCHEMA,
            warehouse=WAREHOUSE,
            role=PROD_ROLE,
        )

        print(f"Creating airbnb forecasting table for city: {city}")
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
        ttm_performance = snowflake_obj.query_to_df(query_ttm_performance, column_name_tolower=True)
        ttm_performance.to_csv("ttm_performance.csv")

        print(f"Shape of ttm_performance: {ttm_performance.shape}")
        snowflake_obj.close()
        snowflake_obj = SonderSnowflake(
            user=SF_USERNAME,
            account=SF_ACCOUNT,
            password=SF_PASSWORD,
            database=DATABASE,
            schema=SCHEMA,
            warehouse=WAREHOUSE,
            role=DWH_ROLE,
        )

        sql_query = f"""
        WITH property AS (
          SELECT ROW_NUMBER() OVER (PARTITION BY property_id ORDER BY report_date DESC) AS rank
               , *
            FROM dwh.airdna.daily_properties_new
            WHERE city = '{city}'
              AND report_date BETWEEN '{month_start_date}' AND '{month_end_date}'
              AND airbnb_property_id IS NOT NULL
        )
           , sonder AS (
          SELECT DISTINCT airbnb_id::STRING AS property_id, 1 AS is_sonder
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
             , property.report_date AS property_report_date
             , property.property_id AS new_property_id
          FROM property
            LEFT JOIN sonder ON property.airbnb_property_id = sonder.property_id
          WHERE property.rank = 1
            AND sonder.is_sonder IS NULL
          ORDER BY property.property_id, property.report_date DESC, property_report_date DESC
        """
        properties = snowflake_obj.query_to_df(sql_query, column_name_tolower=True)
        properties.to_csv("properties.csv")

        print(f"Shape of properties: {properties.shape}")
        properties["reporting_month"] = as_of_month
        properties.reporting_month = properties.reporting_month.astype(str)
        properties = properties.loc[properties.reporting_month <= as_of_month, :].drop_duplicates(
            subset=["property_id"]
        )
        print(f"Shape of properties: {properties.shape}")
        properties.is_sonder = properties.is_sonder.fillna(0)
        # print(properties.head(5))

        # - Merge properties with ttm performance
        full_df = properties.merge(ttm_performance, on="property_id", how="inner")
        print(f"Shape of full_df is: {full_df.shape}")

        # Assign load datetime
        # full_df["createdon"] = createdon
        # - Rename some columns
        full_df.rename(
            columns={
                "listing_url": "url",
                "ttm_number_of_months_revenue_positive": "ttm_months",
                "number_of_reviews": "reviews",
            },
            inplace=True,
        )

        print(full_df.head(10))

        ### Add latest Trulia neighborhood data
        query = f"""
        SELECT DISTINCT TO_VARCHAR(property_id) AS property_id
                      , neighborhood as trulia_neighborhood
                      , TO_VARCHAR(neighborhood_id) AS trulia_neighborhood_id
          FROM thirdparty.trulia.airdna_trulia_neighborhoods_mapping_latest
          WHERE city = '{city}'
        """
        trulia_neighborhoods = snowflake_obj.query_to_df(query, column_name_tolower=True)
        trulia_neighborhoods.to_csv("trulia_neighbhorhoods.csv")

        print(full_df.shape)
        full_df_with_trulia = full_df.merge(trulia_neighborhoods, on="property_id", how="left")
        print(
            f"Shape of df after merging with trulia neighborhoods is: {full_df_with_trulia.shape}"
        )
        del full_df

        ### Add Walkscore data
        # TODO: Next time when I generate walk score, include city

        query = f"""
        SELECT DISTINCT TO_VARCHAR(property_id) AS property_id
                      , walk_score
                      , transit AS transit_score
                      , bike_score
          FROM thirdparty.walkscore.airdna_properties_walkscores_latest
        """
        walk_scores = snowflake_obj.query_to_df(query, column_name_tolower=True)
        walk_scores.to_csv("walk_scores.csv")
        snowflake_obj.close()

        print(f"Shape of walkscore is: {walk_scores.shape}")
        full_df_with_trulia_and_walk_scores = full_df_with_trulia.merge(
            walk_scores, on="property_id", how="left"
        )
        print(
            f"Shape of dataframe after merging with walkscore is: {full_df_with_trulia_and_walk_scores.shape}"
        )
        del full_df_with_trulia

        full_df_with_trulia_and_walk_scores.rename(
            columns={"ttm_adr_native": "ttm_adr", "ttm_revenue_native": "ttm_revenue"},
            inplace=True,
        )

        ## Save results and create placeholder columns

        # Fill missing columns
        for col in output_col_order:
            if col not in full_df_with_trulia_and_walk_scores.columns:
                print(f"Adding {col} and filling it with None because it is missing.")
                full_df_with_trulia_and_walk_scores[col] = None

        full_df_with_trulia_and_walk_scores = full_df_with_trulia_and_walk_scores[output_col_order]
        return full_df_with_trulia_and_walk_scores


@click.command()
@click.option(
    "--save-filename",
    default=None,
    type=click.Path(writable=True, dir_okay=False),
    help="Save resulting CSV file locally with the specified file name "
    "(Default: don't save locally)",
)
def main(save_filename: str):
    airbnb_performance = compute_airbnb_performance()

    logger.info("Saving airbnb performance")
    airbnb_performance.to_csv(save_filename, index=False)


if __name__ == "__main__":
    main()
