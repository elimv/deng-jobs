from python.iadb.queries.registry import register_query


@register_query("airbnb monthly performance")
def airbnb_monthly_performance(**configurations: str) -> str:
    sql = f"""
        WITH daily_properties AS (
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
            FROM dwh.airdna.monthly_performance_new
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
        SELECT daily_properties.property_id
             , monthly_performance.reporting_month
             , daily_properties.bedrooms AS bedroom_count
             , daily_properties.max_guests
             , monthly_performance.number_of_reservations
             , daily_properties.city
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
            LEFT JOIN dwh.airdna.monthly_performance_new AS monthly_performance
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
            -- AirDNA was not scraping Airbnb calendar frequently enough to have accurate data
            -- We exclude the Aug 2019 to Dec 2019 data (inclusive)
            -- See https://app.asana.com/0/0/1199222924061417/f
            AND monthly_performance.reporting_month NOT BETWEEN '2019-08-01' and '2019-12-01'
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
          QUALIFY ROW_NUMBER()
                OVER (PARTITION BY property.airbnb_property_id
                        ORDER BY property.report_date DESC) = 1
          ORDER BY property.airbnb_property_id, property.report_date DESC;
    """
    return sql


@register_query("airbnb city trulia neighborhood")
def airbnb_city_trulia_neighborhood(**configurations: str) -> str:
    sql = """
        SELECT DISTINCT CONCAT('ab-', property_id) AS property_id
                      , neighborhood as trulia_neighborhood
                      , TO_VARCHAR(neighborhood_id) AS trulia_neighborhood_id
          FROM thirdparty.trulia.airdna_trulia_neighborhoods_mapping_latest
          QUALIFY ROW_NUMBER() OVER (PARTITION BY property_id ORDER BY property_id) = 1
        """
    return sql


@register_query("airbnb walkscores")
def airbnb_walkscores(**configurations: str) -> str:
    sql = """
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
