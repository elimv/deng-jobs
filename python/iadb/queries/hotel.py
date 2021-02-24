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
                , reviews AS bookingdotcom_reviews
                , rating AS bookingdotcom_rating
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
