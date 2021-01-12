import os
from dengbase.logger import logger
from typing import Callable, Dict

QUERIES: Dict[str, Callable[..., str]] = {}


def get_query(query_name: str, **override_configurations: str) -> str:
    base_configurations = _get_configurations()
    try:
        query_getter = QUERIES[query_name]
    except KeyError as exc:
        raise ValueError(f"No query registered with the name '{query_name}'!") from exc
    configurations = {**base_configurations, **override_configurations}
    logger.info("Getting query '%s' with configurations: %r", query_name, configurations)
    query = query_getter(**configurations)
    return query


def _get_configurations() -> Dict[str, str]:
    configurations = {
        "database": os.environ["SNOWFLAKE_DATABASE"],
        "airdna_schema": os.environ["AIRDNA_SCHEMA"],
    }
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
        , units.building_id
        , concat_ws('_', units.building_id, units.bedroom_count, units.sleeps) AS building_bed_sleep_id
        , units.city
        , units.bedroom_count
        , units.sleeps
        , units.availability_start_date
        , monthly_unit_economics.currency
        -- Max date for pandas is 2262-04-11, but DB uses 3000-01-01 when dead date is not known
        -- See https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.Timestamp.max.html
        , LEAST(units.approx_dead_date, '2262-04-11') AS approx_dead_date
        , IFNULL(monthly_unit_economics.st_booked_days, 0) AS booked_days
        , IFNULL(monthly_unit_economics.st_available_days, 0) AS bookable_days
        , COALESCE(monthly_unit_economics.str_total, 0) AS str_monthly_revenue_usd
        , COALESCE(monthly_unit_economics.str_total_local, 0) AS str_monthly_revenue_local
        , monthly_unit_economics.currency AS local_currency
    FROM
        {configurations["database"]}.core_data_models.dim_unit AS units
        JOIN unit_date_windows
            ON units.id = unit_date_windows.unit_id
        JOIN month_dates
            ON month_dates.month_start_date
                BETWEEN DATE_TRUNC('month', unit_date_windows.first_available_day)
                    AND DATE_TRUNC('month', unit_date_windows.most_recent_available_day)
        JOIN {configurations["database"]}.core_data_models.agg_unit_economics_monthly_local AS monthly_unit_economics
             ON monthly_unit_economics.unit_id = units.id
                AND monthly_unit_economics.month_date = month_dates.month_start_date
    WHERE units.min_length_of_stay < 30  -- Exclude long-term-rental-only units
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


@register_query("sonder airbnb reviews aggregated by building-bed-sleep")
def get_aggregated_sonder_airbnb_reviews(**configurations: str) -> str:
    query = f"""
    WITH airbnb AS (
        SELECT REGEXP_REPLACE(daily_properties.property_id, '^ab-') AS property_id
           , daily_properties.number_of_reviews
           , daily_properties.rating_overall
           , daily_properties.rating_communication
           , daily_properties.rating_accuracy
           , daily_properties.rating_cleanliness
           , daily_properties.rating_checkin
           , daily_properties.rating_location
        FROM dwh.{configurations["airdna_schema"]}.daily_properties_new_latest AS daily_properties
        WHERE STARTSWITH(daily_properties.property_id, 'ab-')
    ), 
    ratings AS (
        SELECT concat_ws('_', units.building_id, units.br_count, units.sleeps) AS building_bed_sleep_id
           , airbnb.number_of_reviews
           , airbnb.rating_overall
           , airbnb.rating_communication
           , airbnb.rating_accuracy
           , airbnb.rating_cleanliness
           , airbnb.rating_checkin
           , airbnb.rating_location
        FROM {configurations["database"]}.flatbook.units
          JOIN airbnb
              ON units.airbnb_id::VARCHAR = airbnb.property_id
        ORDER BY building_bed_sleep_id
    )
    SELECT ratings.building_bed_sleep_id
         , SUM(ratings.number_of_reviews) AS number_of_reviews
         , SUM(ratings.number_of_reviews * ratings.rating_overall) / NULLIF(SUM(ratings.number_of_reviews), 0) AS rating_overall
         , SUM(ratings.number_of_reviews * ratings.rating_communication) / NULLIF(SUM(ratings.number_of_reviews), 0) AS rating_communication
         , SUM(ratings.number_of_reviews * ratings.rating_accuracy) / NULLIF(SUM(ratings.number_of_reviews), 0) AS rating_accuracy
         , SUM(ratings.number_of_reviews * ratings.rating_cleanliness) / NULLIF(SUM(ratings.number_of_reviews), 0) AS rating_cleanliness
         , SUM(ratings.number_of_reviews * ratings.rating_checkin) / NULLIF(SUM(ratings.number_of_reviews), 0) AS rating_checkin
         , SUM(ratings.number_of_reviews * ratings.rating_location) / NULLIF(SUM(ratings.number_of_reviews), 0) AS rating_location
    FROM ratings
    GROUP BY 
        ratings.building_bed_sleep_id
    ORDER BY 
        ratings.building_bed_sleep_id
    """
    return query


@register_query("sonder trulia neighborhood")
def get_sonder_trulia_neighborhoods(**configurations: str) -> str:
    query = f"""
    SELECT DISTINCT units.building_id
              , trulia.neighborhood_id AS trulia_neighborhood_id
              , trulia.neighborhood AS trulia_neighborhood
    FROM {configurations["database"]}.core_data_models.dim_unit AS units
        LEFT JOIN thirdparty.trulia.sonder_trulia_neighborhoods_mapping_latest AS trulia
              ON trulia.unit_id = units.id
    WHERE trulia.neighborhood_id IS NOT NULL
    """
    return query


@register_query("sonder walkscores")
def get_sonder_walkscores(**configurations: str) -> str:
    query = f"""
    SELECT DISTINCT building_id::INT AS building_id
              , walk_score
              , transit_score
              , bike_score
    FROM thirdparty.walkscore.sonder_walkscores_latest
    """
    return query


@register_query("sonder building features")
def get_buildings_and_features(**configurations: str) -> str:
    query = f"""
    WITH building_features AS (
        SELECT concat_ws('_', units.building_id, units.bedroom_count, units.sleeps) AS building_bed_sleep_id
             , units.building_id
             , units.bedroom_count AS bedrooms
             , units.sleeps
             , MIN(units.availability_start_date) AS first_unit_live_date
             , MAX(units.availability_start_date) AS latest_unit_live_date
            -- Max date for pandas is 2262-04-11, but DB uses 3000-01-01 when dead date is not known
            -- See https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.Timestamp.max.html
             , LEAST(MIN(units.approx_dead_date), '2262-04-11') AS first_unit_approx_dead_date
             , LEAST(MAX(units.approx_dead_date), '2262-04-11') AS latest_unit_approx_dead_date
             , MAX(amenities.communal_pool OR amenities.private_pool) AS pool
             , MAX(amenities.fitness_room_or_equipment) AS gym
             , MAX(IFNULL(amenities.outdoor_space, 'none') NOT IN ('none', '')) AS outdoor_space
        FROM {configurations["database"]}.core_data_models.dim_unit AS units
        LEFT JOIN {configurations["database"]}.flatbook.units AS amenities
            ON units.id = amenities.id
        GROUP BY units.building_id, units.bedroom_count, units.sleeps
    )

    SELECT building_features.building_bed_sleep_id
         , buildings.id AS building_id
         , building_features.first_unit_live_date
         , building_features.latest_unit_live_date
         , building_features.first_unit_approx_dead_date
         , building_features.latest_unit_approx_dead_date
         , buildings.address
         , buildings.town AS city
         , buildings.latitude
         , buildings.longitude
         , building_features.pool
         , building_features.gym
         , building_features.outdoor_space
         , building_features.bedrooms
         , building_features.sleeps
    FROM building_features
    LEFT JOIN {configurations["database"]}.flatbook.buildings
          ON buildings.id = building_features.building_id
    WHERE building_features.building_bed_sleep_id IS NOT NULL
    ORDER BY building_id, building_features.bedrooms, building_features.sleeps
    """
    return query


@register_query("create sonder forecasting table")
def create_sonder_forecasting_table(**configurations: str) -> str:
    sql = f"""
    CREATE OR REPLACE TABLE {configurations['database']}.ia_forecasting.{configurations['table']} (
        building_bed_sleep_id VARCHAR(100) NOT NULL,
        market VARCHAR(100),
        address VARCHAR(500),
        trulia_neighborhood VARCHAR(100),
        trulia_neighborhood_id VARCHAR(100),
        city VARCHAR(100),
        latitude NUMBER(9,6),
        longitude NUMBER(9,6),
        number_of_units_included NUMBER(38,0),
        number_of_unit_months_included NUMBER(38,0),
        number_of_adjusted_unit_months_included NUMBER(38,0),
        bedrooms NUMBER(38,0),
        sleeps NUMBER(38,0),
        first_unit_live_date TIMESTAMP_TZ(9),
        latest_unit_live_date TIMESTAMP_TZ(9),
        first_unit_approx_dead_date DATE,
        latest_unit_approx_dead_date DATE,
        pool BOOLEAN,
        gym BOOLEAN,
        outdoor_space BOOLEAN,
        report_date DATE,
        sum_of_ttm_unadjusted_str_revenue_local FLOAT,
        sum_of_ttm_fully_adjusted_str_revenue_local FLOAT,
        sum_of_ttm_official_str_revenue_local FLOAT,
        sum_of_ttm_bookable_days NUMBER(38,0),
        sum_of_ttm_booked_days NUMBER(38,0),
        ttm_occupancy FLOAT,
        ttm_unadjusted_str_revpar_local FLOAT,
        ttm_fully_adjusted_str_revpar_local FLOAT,
        ttm_official_str_revpar_local FLOAT,
        local_currency VARCHAR(12),
        number_of_reviews NUMBER(38,0),
        rating_overall FLOAT,
        rating_communication FLOAT,
        rating_accuracy FLOAT,
        rating_cleanliness FLOAT,
        rating_checkin FLOAT,
        rating_location FLOAT,
        walk_score FLOAT,
        transit_score FLOAT,
        bike_score FLOAT,
        createdon TIMESTAMP_TZ(9)
    );
    """
    return sql


@register_query("grant table permissions to role")
def grant_table_permissions_to_role(**configurations: str) -> str:
    sql = f"""
    GRANT {configurations["grant"]}
    ON TABLE {configurations["database"]}.ia_forecasting.{configurations["table"]}
    TO ROLE {configurations["role"]};
    """
    return sql


@register_query("grant table ownership to sysadmin")
def grant_table_ownerships_to_role(**configurations: str) -> str:
    sql = f"""
    GRANT OWNERSHIP
    ON TABLE {configurations["database"]}.ia_forecasting.{configurations["table"]}
    TO ROLE sysadmin;
    """
    return sql


@register_query("swap tables")
def swap_sonder_performance_tables(**configurations: str) -> str:
    sql = f"""
    ALTER TABLE {configurations["database"]}.ia_forecasting.{configurations["destination_table"]}
    SWAP WITH {configurations["database"]}.ia_forecasting.{configurations["source_table"]};
    """
    return sql


@register_query("create sonder performance view")
def create_sonder_performance_view(**configurations: str) -> str:
    sql = f"""
    CREATE OR REPLACE VIEW {configurations["database"]}.ia_forecasting.sonder_forecasting_latest
    COMMENT = 'SONDER FORECASTING TABLE LATEST VIEW'
        AS
        SELECT building_bed_sleep_id
             , market
             , address
             , trulia_neighborhood
             , trulia_neighborhood_id
             , city
             , latitude
             , longitude
             , number_of_units_included
             , number_of_unit_months_included
             , number_of_adjusted_unit_months_included
             , bedrooms
             , sleeps
             , first_unit_live_date
             , latest_unit_live_date
             , first_unit_approx_dead_date
             , latest_unit_approx_dead_date
             , report_date
             , round(sum_of_ttm_unadjusted_str_revenue_local, 4) AS sum_of_ttm_unadjusted_str_revenue_local
             , round(sum_of_ttm_fully_adjusted_str_revenue_local, 4) AS sum_of_ttm_fully_adjusted_str_revenue_local
             , round(sum_of_ttm_official_str_revenue_local, 4) AS sum_of_ttm_official_str_revenue_local
             , sum_of_ttm_bookable_days
             , sum_of_ttm_booked_days
             , round(ttm_occupancy, 4) AS ttm_occupancy
             , round(ttm_unadjusted_str_revpar_local, 4) AS ttm_unadjusted_str_revpar_local
             , round(ttm_fully_adjusted_str_revpar_local, 4) AS ttm_fully_adjusted_str_revpar_local
             , round(ttm_official_str_revpar_local, 4) AS ttm_official_str_revpar_local
             , local_currency AS local_currency
             , pool
             , gym
             , outdoor_space
             , number_of_reviews
             , round(rating_overall, 1) AS rating_overall
             , round(rating_communication, 1) AS rating_communication
             , round(rating_accuracy, 1) AS rating_accuracy
             , round(rating_cleanliness, 1) AS rating_cleanliness
             , round(rating_checkin, 1) AS rating_checkin
             , round(rating_location, 1) AS rating_location
             , walk_score
             , transit_score
             , bike_score
          FROM sonder_forecasting
          WHERE (sum_of_ttm_bookable_days/number_of_units_included) > 60;
    """
    return sql


@register_query("drop table")
def drop_table(**configurations: str) -> str:
    sql = f"""
    DROP TABLE IF EXISTS {configurations["database"]}.ia_forecasting.{configurations["table"]};
    """
    return sql


@register_query("airbnb monthly performance")
def airbnb_monthly_performance(**configurations: str) -> str:
    sql = f"""
        WITH monthly_performance AS (
          SELECT *
            FROM dwh.airdna.monthly_performance_new_latest AS monthly_performance
              QUALIFY row_number()
                        OVER (PARTITION BY
                          monthly_performance.property_id
                          , monthly_performance.reporting_month
                          ORDER BY monthly_performance.snapshot_date DESC) = 1
        ),
        daily_properties AS (
          SELECT *
            FROM dwh.airdna.daily_properties_new_latest AS daily_properties
              QUALIFY row_number()
                        OVER (PARTITION BY
                          daily_properties.property_id
                          ORDER BY daily_properties.snapshot_date DESC) = 1
        ),
        months AS (
          SELECT DISTINCT month_start_date
            FROM prod_repl_dev.core_data_models.dim_date
        ),
        airbnb_property_start_end_dates AS (
          SELECT property_id
               , MIN(reporting_month) AS start_of_data
               , DATE_TRUNC('MONTH', ADD_MONTHS(CURRENT_DATE(), -1)) AS start_of_last_month
            FROM dwh.airdna.monthly_performance_new_latest
            WHERE property_id LIKE 'ab-%'
              AND city = '{configurations["city"]}'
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
             , monthly_performance.reporting_month
             , monthly_performance.bedrooms AS bedroom_count
             , daily_properties.max_guests
             , monthly_performance.number_of_reservations
             , monthly_performance.city
             , coalesce(monthly_performance.revenue_native, 0) AS revenue_local
             , monthly_performance.reservation_days
             , monthly_performance.available_days
             , monthly_performance.blocked_days
             , (COALESCE(monthly_performance.reservation_days, 0)
                  + COALESCE(monthly_performance.available_days, 0)) AS bookable_days
             , DATEDIFF(MONTH
                  , airbnb_property_start_end_dates.start_of_data
                  , monthly_performance.reporting_month) AS lifetime_months_live
             , monthly_performance.currency_native AS local_currency
          FROM airbnb_property_calendar
            LEFT JOIN monthly_performance
                      ON airbnb_property_calendar.property_id = monthly_performance.property_id
                        AND airbnb_property_calendar.month_start = monthly_performance.reporting_month
            LEFT JOIN airbnb_property_start_end_dates
                      ON airbnb_property_start_end_dates.property_id = monthly_performance.property_id
            LEFT JOIN daily_properties
                      ON daily_properties.property_id = monthly_performance.property_id
          WHERE daily_properties.property_id LIKE 'ab-%'
            AND daily_properties.city = '{configurations["city"]}'
            AND daily_properties.bedrooms <= 5
            AND daily_properties.listing_type = 'Entire home/apt'
            AND daily_properties.minimum_stay <= 3
            AND daily_properties.max_guests <= (daily_properties.bedrooms*2 + 2)
            AND daily_properties.country IS NOT NULL
            AND monthly_performance.occupancy_rate BETWEEN 0.25 AND 0.9
          ORDER BY property_id, reporting_month;
    """
    return sql


@register_query("airbnb city property details")
def airbnb_city_property_details(**configurations: str) -> str:
    sql = f"""
        WITH sonder AS (
          SELECT DISTINCT airbnb_id::STRING AS property_id, TRUE AS is_sonder
            FROM prod_repl.flatbook.units
            WHERE airbnb_id IS NOT NULL
        )
        SELECT CONCAT('ab-', property.airbnb_property_id) AS property_id
             , property.listing_url
             , property.listing_title
             , property.property_type
             , property.listing_type
             , property.bedrooms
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
             , property.parsed_amenity:outdoor_space::BOOLEAN AS outdoor_space
             , property.parsed_amenity:elevator::BOOLEAN AS elevator
             , property.parsed_amenity:buzzer::BOOLEAN AS buzzer
             , property.parsed_amenity:jacuzzi::BOOLEAN AS hottub
             , property.parsed_amenity:doorman::BOOLEAN AS doorman
             , property.exact_loaction AS exact_location
             , property.cleaning_fee_usd
             , property.cleaning_fee_native AS cleaning_fee_local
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
             , COALESCE(sonder.is_sonder, FALSE) AS is_sonder
             , property.report_date
          FROM dwh.airdna.daily_properties_new AS property
            LEFT JOIN sonder ON property.airbnb_property_id = sonder.property_id
          WHERE sonder.is_sonder IS NULL
              AND property.city = '{configurations['city']}'
              AND property.airbnb_property_id IS NOT NULL
          QUALIFY ROW_NUMBER() OVER (PARTITION BY property.airbnb_property_id ORDER BY property.report_date DESC) = 1
          ORDER BY property.airbnb_property_id, property.report_date DESC;
    """
    return sql


@register_query("airbnb city trulia neighborhood")
def airbnb_city_trulia_neighborhood(**configurations: str) -> str:
    sql = f"""
        SELECT DISTINCT CONCAT('ab-', property_id) AS property_id
                      , neighborhood as trulia_neighborhood
                      , TO_VARCHAR(neighborhood_id) AS trulia_neighborhood_id
          FROM thirdparty.trulia.airdna_trulia_neighborhoods_mapping_latest
          QUALIFY ROW_NUMBER() OVER (PARTITION BY property_id ORDER BY property_id) = 1
        """
    return sql


@register_query("airbnb walkscores")
def airbnb_walkscores(**configurations: str) -> str:
    sql = f"""
        SELECT DISTINCT CONCAT('ab-', property_id) AS property_id
                              , walk_score
                              , transit AS transit_score
                              , bike_score
        FROM thirdparty.walkscore.airdna_properties_walkscores_latest
        QUALIFY ROW_NUMBER() OVER (PARTITION BY property_id ORDER BY property_id) = 1
        """
    return sql


@register_query("create airbnb forecasting table")
def create_airbnb_forecasting_table(**configurations: str) -> str:
    sql = f"""
    CREATE OR REPLACE TABLE {configurations['database']}.ia_forecasting.{configurations['table']} (
        property_id VARCHAR(56) NOT NULL,
        reporting_month DATE NOT NULL,
        listing_url VARCHAR(1000),
        listing_title VARCHAR(16777216),
        property_type VARCHAR(1000),
        city VARCHAR(56),
        bedrooms FLOAT,
        sleeps NUMBER(38,0),
        ttm_number_of_months_included NUMBER(38, 0),
        ttm_number_of_months_adjusted NUMBER(38, 0),
        ttm_occupancy FLOAT,
        ttm_unadjusted_revenue_local FLOAT,
        ttm_fully_adjusted_revenue_local FLOAT,
        ttm_official_revenue_local FLOAT,
        ttm_unadjusted_revpar_local FLOAT,
        ttm_fully_adjusted_revpar_local FLOAT,
        ttm_official_revpar_local FLOAT,
        ttm_unadjusted_adr_local FLOAT,
        ttm_fully_adjusted_adr_local FLOAT,
        ttm_official_adr_local FLOAT,
        local_currency VARCHAR(12),
        ttm_booked_days NUMBER(38,0),
        ttm_bookable_days NUMBER(38,0),
        ttm_available_days NUMBER(38,0),
        ttm_blocked_days NUMBER(38,0),
        ttm_number_of_reservations NUMBER(38,0),
        trulia_neighborhood VARCHAR(512),
        trulia_neighborhood_id VARCHAR(56),
        longitude NUMBER(9,6),
        latitude NUMBER(9,6),
        number_of_reviews NUMBER(38,0),
        rating_overall FLOAT,
        rating_accuracy FLOAT,
        rating_cleanliness FLOAT,
        rating_location FLOAT,
        rating_value FLOAT,
        pool BOOLEAN,
        gym BOOLEAN,
        kitchen BOOLEAN,
        washer BOOLEAN,
        dryer BOOLEAN,
        free_parking BOOLEAN,
        elevator BOOLEAN,
        buzzer BOOLEAN,
        hottub BOOLEAN,
        internet BOOLEAN,
        exact_location BOOLEAN,
        superhost BOOLEAN,
        doorman BOOLEAN,
        walk_score FLOAT,
        transit_score FLOAT,
        bike_score FLOAT,
        createdon TIMESTAMP_TZ(6),
        cleaning_fee_usd FLOAT,
        cleaning_fee_local FLOAT,
        zipcode VARCHAR(56),
        airdna_neighborhood VARCHAR(512),
        lifetime_months_live NUMBER(38,0),
        minimum_stay FLOAT,
        listing_type VARCHAR(512)
        );
    """
    return sql


@register_query("create airbnb performance view")
def create_airbnb_performance_view(**configurations: str) -> str:
    sql = f"""CREATE OR REPLACE VIEW {configurations["database"]}.ia_forecasting.airbnb_forecasting_latest
    COMMENT ='AIRDNA FORECASTING TABLE LATEST VIEW'
    AS
    SELECT property_id
         , reporting_month
         , listing_url
         , listing_title
         , listing_type
         , property_type
         , city
         , bedrooms
         , sleeps
         , ttm_number_of_months_included
         , ttm_number_of_months_adjusted
         , ROUND(ttm_occupancy, 4) AS ttm_occupancy
         , ROUND(ttm_unadjusted_revenue_local, 4) AS ttm_unadjusted_revenue_local
         , ROUND(ttm_fully_adjusted_revenue_local, 4) AS ttm_fully_adjusted_revenue_local
         , ROUND(ttm_official_revenue_local, 4) AS ttm_official_revenue_local
         , ROUND(ttm_unadjusted_revpar_local, 4) AS ttm_unadjusted_revpar_local
         , ROUND(ttm_fully_adjusted_revpar_local, 4) AS ttm_fully_adjusted_revpar_local
         , ROUND(ttm_official_revpar_local, 4) AS ttm_official_revpar_local
         , ROUND(ttm_unadjusted_adr_local, 4) AS ttm_unadjusted_adr_local
         , ROUND(ttm_fully_adjusted_adr_local, 4) AS ttm_fully_adjusted_adr_local
         , ROUND(ttm_official_adr_local, 4) AS ttm_official_adr_local
         , local_currency
         , ttm_booked_days
         , ttm_bookable_days
         , ttm_available_days
         , ttm_blocked_days
         , ttm_number_of_reservations
         , trulia_neighborhood
         , trulia_neighborhood_id
         , longitude
         , latitude
         , number_of_reviews
         , rating_overall
         , rating_accuracy
         , rating_cleanliness
         , rating_location
         , rating_value
         , pool
         , gym
         , kitchen
         , washer
         , dryer
         , free_parking
         , elevator
         , buzzer
         , hottub
         , internet
         , exact_location
         , superhost
         , doorman
         , walk_score
         , transit_score
         , bike_score
         , cleaning_fee_local
         , zipcode
         , airdna_neighborhood
         , lifetime_months_live
         , minimum_stay
      FROM "AIRBNB_FORECASTING" AS a
      WHERE createdon = (SELECT MAX(createdon)
                           FROM AIRBNB_FORECASTING
                           WHERE property_id = a.property_id
                             AND reporting_month = a.reporting_month)
        AND a.minimum_stay <= 3
        AND a.sleeps <= (a.bedrooms * 2) + 2
        AND a.ttm_bookable_days >= 150
        AND LOWER(a.listing_type) = 'entire home/apt'
        AND ttm_occupancy >= 0.3;
    """
    return sql
