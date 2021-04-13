from python.iadb.queries.registry import register_query


@register_query("hotel trulia neighborhood")
def get_hotel_trulia_neighborhoods(**configurations: str) -> str:
    query = """
    SELECT DISTINCT hotelid AS hotel_id
              , trulia.neighborhood_id AS trulia_neighborhood_id
              , trulia.neighborhood AS trulia_neighborhood
    FROM thirdparty.trulia.hotel_trulia_neighborhoods_mapping_latest AS trulia
    WHERE trulia.neighborhood_id IS NOT NULL
    """
    return query


@register_query("hotel walkscores")
def get_hotel_walkscores(**configurations: str) -> str:
    query = """
    SELECT DISTINCT hotelid AS hotel_id
              , walk_score
              , transit_score
              , bike_score
    FROM thirdparty.walkscore.hotel_walkscores_latest
    """
    return query


@register_query("hotel booking.com reviews/ratings")
def get_hotel_bookingcom_reviews_and_ratings(**configurations: str) -> str:
    query = """
    SELECT DISTINCT hotelid AS hotel_id
                , reviews AS bookingdotcom_number_of_reviews
                , rating AS bookingdotcom_overall_rating
                , location_rating AS bookingdotcom_location_rating
                , facilities_rating AS bookingdotcom_facilities_rating
                , cleanliness_rating AS bookingdotcom_cleanliness_rating
                , comfort_rating AS bookingdotcom_comfort_rating
                , value_for_money_rating AS bookingdotcom_value_for_money_rating
                , url AS bookingdotcom_listing_url
                , pool
                , gym
    FROM thirdparty.booking.hotel_reviews_ratings
    """
    return query


@register_query("smith travel research hotel locations")
def get_smith_travel_research_hotel_locations(**configurations: str) -> str:
    query = f"""
    SELECT hotel_id
         , latitude
         , longitude
         , address
    FROM {configurations["database"]}.ia_forecasting.smith_travel_research_hotel_locations;
    """
    return query


@register_query("smith travel research census data for existing hotels")
def get_smith_travel_research_census_data_for_existing_hotels(**configurations: str) -> str:
    query = f"""
    SELECT hotel_id
     , rooms
     , longitude
     , latitude
     , affiliation AS hotel_brand
     , parent_company_name AS hotel_parent_company
     , CONCAT_WS(', ', address_1, city, state, country, postal_code) AS address
    FROM {configurations["database"]}.ia_forecasting.smith_travel_research_census_existing_latest
    """
    return query


@register_query("create hotel forecasting table")
def create_airbnb_forecasting_table(**configurations: str) -> str:
    sql = f"""
    CREATE OR REPLACE TABLE {configurations['database']}.ia_forecasting.{configurations['table']} (
        hotel_id VARCHAR(50) NOT NULL,
        compset_id VARCHAR(50),
        hotel_name VARCHAR(256),
        reporting_month DATE NOT NULL,
        city VARCHAR(100),
        address VARCHAR(300),
        latitude NUMBER(9,6),
        longitude NUMBER(9,6),
        brand VARCHAR(128),
        parent_company VARCHAR(512),
        chain_scale VARCHAR(30),
        rooms NUMBER(38,0),
        ttm_compset_booked_days NUMBER(38, 0),
        ttm_compset_bookable_days NUMBER(38, 0),
        ttm_compset_occupancy FLOAT,
        ttm_compset_unadjusted_revenue_local FLOAT,
        ttm_number_of_months_included NUMBER(38, 0),
        ttm_compset_fully_adjusted_revenue_local FLOAT,
        ttm_compset_official_revenue_local FLOAT,
        ttm_compset_unadjusted_revpar_local FLOAT,
        ttm_compset_fully_adjusted_revpar_local FLOAT,
        ttm_compset_official_revpar_local FLOAT,
        ttm_compset_unadjusted_adr_local FLOAT,
        ttm_compset_fully_adjusted_adr_local FLOAT,
        ttm_compset_official_adr_local FLOAT,
        local_currency VARCHAR(12),
        data_source VARCHAR(32),
        bookingdotcom_number_of_reviews NUMBER(38,0),
        bookingdotcom_overall_rating FLOAT,
        bookingdotcom_location_rating FLOAT,
        bookingdotcom_facilities_rating FLOAT,
        bookingdotcom_cleanliness_rating FLOAT,
        bookingdotcom_value_for_money_rating FLOAT,
        bookingdotcom_comfort_rating FLOAT,
        bookingdotcom_listing_url VARCHAR(512),
        pool BOOLEAN,
        gym BOOLEAN,
        trulia_neighborhood_id VARCHAR(56),
        trulia_neighborhood VARCHAR(100),
        walk_score FLOAT,
        transit_score FLOAT,
        bike_score FLOAT,
        createdon TIMESTAMP_NTZ(9)
        );
    """
    return sql


@register_query("create hotel performance view")
def create_hotel_performance_view(**configurations: str) -> str:
    sql = f"""CREATE OR REPLACE VIEW {configurations["database"]}.ia_forecasting.hotel_forecasting_latest
    COMMENT ='HOTEL FORECASTING TABLE LATEST VIEW'
    AS
    SELECT hotel_id
    , compset_id
    , hotel_name
    , reporting_month
    , city
    , address
    , latitude
    , longitude
    , brand
    , parent_company
    , chain_scale
    , rooms
    , ttm_number_of_months_included
    , ROUND(ttm_compset_occupancy, 4) as ttm_compset_occupancy
    , ROUND(ttm_compset_unadjusted_revpar_local, 4) as ttm_compset_unadjusted_revpar_local
    , ROUND(ttm_compset_fully_adjusted_revpar_local, 4) as ttm_compset_fully_adjusted_revpar_local
    , ROUND(ttm_compset_official_revpar_local, 4) as ttm_compset_official_revpar_local
    , ROUND(ttm_compset_unadjusted_revenue_local, 4) as ttm_compset_unadjusted_revenue_local
    , ROUND(ttm_compset_fully_adjusted_revenue_local, 4) as ttm_compset_fully_adjusted_revenue_local
    , ROUND(ttm_compset_official_revenue_local, 4) as ttm_compset_official_revenue_local
    , ROUND(ttm_compset_unadjusted_adr_local, 4) as ttm_compset_unadjusted_adr_local
    , ROUND(ttm_compset_fully_adjusted_adr_local, 4) as ttm_compset_fully_adjusted_adr_local
    , ROUND(ttm_compset_official_adr_local, 4) as ttm_compset_official_adr_local
    , local_currency
    , bookingdotcom_number_of_reviews
    , bookingdotcom_overall_rating
    , bookingdotcom_location_rating
    , bookingdotcom_facilities_rating
    , bookingdotcom_cleanliness_rating
    , bookingdotcom_comfort_rating
    , bookingdotcom_value_for_money_rating
    , pool
    , gym
    , trulia_neighborhood_id
    , trulia_neighborhood
    , walk_score
    , transit_score
    , bike_score
    , data_source
    from HOTEL_FORECASTING AS h
    where createdon = (SELECT MAX(createdon)
                       FROM HOTEL_FORECASTING
                       WHERE hotel_id = h.hotel_id
                            AND reporting_month = h.reporting_month);
    """
    return sql
