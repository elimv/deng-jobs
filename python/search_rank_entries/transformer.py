import os
import pandas as pd
from dengbase.sonder_snowflake import SonderSnowflake
from re import search
from urllib.parse import parse_qs, urlparse

from . import constants

# PROD = setl.db_controller.get_db_controller('prod', verbose_logging=False)

PROD = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="prod_etl",
    account="yq44389.us-east-1",
    role="prod_writeread",
    database="prod_repl",
    schema="importio",
)

# PROD = setl.snow_controller.get_snow_controller('prod_etl', 'production')
# PROD.get_engine()

homeaway_query = """
        SELECT id AS unit_id, homeaway_nbr::text AS channel_listing_id
        FROM flatbook.units
        WHERE live = true AND homeaway_nbr IS NOT NULL
"""


def homeaway(raw_df):
    units_df = PROD.query_to_df(homeaway_query)
    units_df.columns = map(str.lower, units_df.columns)
    units_df = units_df.set_index("channel_listing_id")

    output_df = pd.DataFrame(index=raw_df.index)
    output_df["channel_listing_id"] = raw_df["AdName_link"].apply(
        lambda z: z.split("/")[-1].replace("p", "")
    )

    output_df = output_df.join(units_df, on="channel_listing_id", how="left")

    output_df["city"] = (
        raw_df["url"]
        .apply(lambda z: urlparse(z).path.split("/")[2].split(":")[-1])
        .apply(lambda z: constants.HOMEAWAY_CITIES[int(z)])
    )

    output_df["page"] = raw_df["url"].apply(lambda z: int(z.split(":")[-1]))

    output_df["channel"] = "homeaway"
    output_df["observation_date"] = _observation_date()
    output_df["brand"] = raw_df["AdName"].apply(_parse_brand)

    output_df = _apply_rank(output_df)

    # If there is a unit_id, then it must be a Sonder unit
    output_df.loc[output_df.unit_id.notnull(), "brand"] = "sonder"

    return output_df


def trip_advisor(raw_df):
    units_df = PROD.query_to_df(
        """
        SELECT id AS unit_id, ad_name
        FROM flatbook.units
        WHERE live = true
    """
    )
    units_df.columns = map(str.lower, units_df.columns)
    units_df = units_df.set_index("ad_name")

    output_df = pd.DataFrame(index=raw_df.index)
    output_df["ad_name"] = raw_df["AdName"]
    output_df = output_df.join(units_df, on="ad_name", how="outer")

    output_df["channel"] = "trip_advisor"
    output_df["observation_date"] = _observation_date()
    output_df["brand"] = raw_df["AdName"].apply(_parse_brand)

    output_df["page"] = (
        raw_df["url"]
        .map(lambda name: int(search(".+Reviews-oa([0-9]+).+", name).group(1)))
        .map(lambda offset: divmod(offset, 50)[0] + 1)
    )

    output_df["city"] = (
        raw_df["url"]
        .map(lambda url: int(search(".+VacationRentals-g([0-9]+).+", url).group(1)))
        .map(lambda city_id: constants.TRIP_ADVISOR_CITIES[city_id])
    )

    output_df = _apply_rank(output_df)

    # NOTE: Manually adding channel_listing_id for now. No obvious way to extract from TA
    return output_df.assign(channel_listing_id=None)


def expedia(raw_df):
    units_df = PROD.query_to_df(
        """
        SELECT b.id                      AS building_id,
               ud.building_ref_adj       AS building_ref,
               count(u.id)               AS num_units,
               ud.city                   AS city,
               u.expedia_hotel_id::text  AS channel_listing_id
        FROM PROD_REPL.FLATBOOK.UNITS u
        LEFT JOIN PROD_REPL.FLATBOOK.BUILDINGS b ON b.id = u.building_id
        LEFT JOIN PROD_REPL.DASHBOARDS.UNITS_DERIVED ud ON ud.id = u.id
        WHERE u.life_status = 'complete'
          AND EXPEDIA_HOTEL_ID IS NOT NULL
          AND BOOKINGCOM_HOTEL_ID IS NOT NULL
        GROUP BY 1,
                 2,
                 4,
                 5
        ORDER BY 4,
                 2
    """
    )
    units_df.columns = map(str.lower, units_df.columns)
    units_df = units_df.set_index("channel_listing_id")

    output_df = pd.DataFrame(index=raw_df.index)
    output_df["channel"] = "expedia"
    output_df["page"] = 0
    output_df["observation_date"] = _observation_date()
    output_df["brand"] = raw_df["AdName"].apply(_parse_brand)

    output_df["channel_listing_id"] = (
        raw_df["AdText_link"]
        .map(lambda url: urlparse(url).path.__str__())
        .map(lambda path: path.split("."))
        .map(lambda hotel_ids: hotel_ids[1][1:] if len(hotel_ids) > 1 else None)
    )

    output_df = output_df.join(units_df, on="channel_listing_id", how="left")

    # output_df["page"] = raw_df["url"] \
    #     .map(lambda url: int(parse_qs(urlparse(url).query)["page"][0]))

    output_df["city"] = (
        raw_df["url"]
        .map(lambda url: int(parse_qs(urlparse(url).query)["regionId"][0]))
        .map(lambda region_id: constants.EXPEDIA_CITIES[region_id])
    )

    output_df = _apply_rank(output_df)

    # If there is a unit_id, then it must be a Sonder unit
    output_df.loc[output_df.building_ref.notnull(), "brand"] = "sonder"

    return output_df


def airbnb(raw_df):
    units_df = PROD.query_to_df(
        """
        SELECT id AS unit_id, airbnb_id::text AS channel_listing_id
        FROM flatbook.units
        WHERE live = true AND airbnb_id IS NOT NULL
    """
    )
    units_df.columns = map(str.lower, units_df.columns)
    units_df = units_df.set_index("channel_listing_id")

    output_df = pd.DataFrame(index=raw_df.index)

    output_df["channel"] = "airbnb"
    output_df["observation_date"] = _observation_date()

    output_df["channel_listing_id"] = raw_df["AdName_link"].map(
        lambda url: urlparse(url).path.split("/")[-1]
    )

    output_df = output_df.join(units_df, on="channel_listing_id", how="left")

    output_df["city"] = (
        raw_df["url"]
        .map(lambda url: urlparse(url).path.split("/")[2])
        .map(lambda city: constants.AIRBNB_CITIES[city])
    )

    output_df["page"] = (
        raw_df["url"]
        .map(lambda url: parse_qs(urlparse(url).query)["section_offset"][0])
        .map(lambda offset: int(offset) + 1)
    )

    output_df["brand"] = raw_df["AdName"].apply(_parse_brand)
    output_df = _apply_rank(output_df)

    # If there is a unit_id, then it must be a Sonder unit
    output_df.loc[output_df.unit_id.notnull(), "brand"] = "sonder"

    return output_df


def bookingcom(raw_df):
    units_df = PROD.query_to_df(
        """
        SELECT b.id                      AS building_id,
               ud.building_ref_adj       AS building_ref,
               count(u.id)               AS num_units,
               ud.city                   AS city,
               u.bookingcom_hotel_id     AS channel_listing_id
        FROM PROD_REPL.FLATBOOK.UNITS u
        LEFT JOIN PROD_REPL.FLATBOOK.BUILDINGS b ON b.id = u.building_id
        LEFT JOIN PROD_REPL.DASHBOARDS.UNITS_DERIVED ud ON ud.id = u.id
        WHERE u.life_status = 'complete'
          AND EXPEDIA_HOTEL_ID IS NOT NULL
          AND BOOKINGCOM_HOTEL_ID IS NOT NULL
        GROUP BY 1,
                 2,
                 4,
                 5
        ORDER BY 4,
                 2
    """
    )
    units_df.columns = map(str.lower, units_df.columns)
    units_df = units_df.set_index("channel_listing_id")
    output_df = pd.DataFrame(index=raw_df.index)

    output_df["channel"] = "bookingcom"
    output_df["channel_listing_id"] = raw_df["HotelId"]
    output_df["observation_date"] = _observation_date()
    output_df = output_df.join(units_df, on="channel_listing_id", how="left")

    output_df["brand"] = raw_df["AdName"].apply(_parse_brand)

    output_df["page"] = (
        raw_df["url"]
        .map(lambda url: int(search(".+offset=([0-9]+)", url).group(1)))
        .map(lambda offset: divmod(offset, 15)[0] + 1)
    )

    output_df["city"] = (
        raw_df["url"]
        .map(lambda url: search(".+dest_id=([-,0-9]+).+", url).group(1))
        .map(lambda dest_id: constants.BOOKINGCOM_CITIES[dest_id])
    )

    output_df = _apply_rank(output_df)

    # If there is a unit_id, then it must be a Sonder unit
    output_df.loc[output_df.building_ref.notnull(), "brand"] = "sonder"
    return output_df


def _parse_brand(ad_name):
    if "sonder" in ad_name.lower():
        return "sonder"
    elif "stay alfred" in ad_name.lower():
        return "stay_alfred"
    elif "stayalfred" in ad_name.lower():
        return "stay_alfred"
    else:
        return "other"


# Applies an internal rank
# dataframe has a 'city' column
def _apply_rank(df):
    df["rownum"] = range(df.shape[0])
    df["rank"] = df.reset_index().groupby("city")["rownum"].rank().map(int)
    return df.drop(["rownum"], axis="columns")


def _observation_date():
    return pd.to_datetime("today")
