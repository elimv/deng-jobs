import argparse
import datetime
import json
import logging
import os
import pyspark.sql.functions as F
import re
import sys
from dengbase.aws.s3_hook import S3Hook
from dengbase.aws.secrets_manager import SecretsManager
from pyspark.sql import Row, SparkSession, Window
from pyspark.sql.functions import from_json, input_file_name
from pyspark.sql.types import *
from snowflake.sqlalchemy import URL
from sqlalchemy import create_engine
from urllib.parse import urlparse

# os.environ["PYSPARK_PYTHON"] = "./environment/bin/python"
# os.environ["PYTHONPATH"] = os.environ['PYTHONPATH']

testing = False
logging.basicConfig(format="%(asctime)s:%(levelname)s:%(message)s", level=logging.INFO)
logging.getLogger("py4j.java_gateway").setLevel(logging.ERROR)
logger = logging.getLogger(__name__)

parser = argparse.ArgumentParser()
parser.add_argument("s3_bucket")
parser.add_argument("database")
parser.add_argument("role")
parser.add_argument("warehouse")

args = parser.parse_args()
s3_bucket = args.s3_bucket
database = args.database
role = args.role
warehouse = args.warehouse

s3 = S3Hook()
secrets_manager = SecretsManager()
secret = json.loads(secrets_manager.get_secret("prod/ally/env"))
database_user = secret.get("SNOWFLAKE_USER")
database_password = secret.get("SNOWFLAKE_PASSWORD")

logger.info(f"Current user home: {os.path.expanduser('~')}")
logger.info(f"Python executable path: {sys.executable}")
logger.info(f"Python version: {sys.version}")

logger.info(f"env: {os.environ}")


logger.info(f"Using database: {database} and s3 bucket: {s3_bucket}")

airdna_schema = "airdna"
airdna_monitoring_schema = "airdna_monitoring"
property_table_name = "daily_properties_new"
property_latest_table_name = "daily_properties_new_latest"
market_table_name = "markets"
log_data_history_table_name = "data_job_history"

PROPERTIES_WORKING_KEY = "airdna/working/daily_properties_new/"
PROPERTIES_CURATED_KEY = f"s3://{s3_bucket}/airdna/curated/daily_properties_new/"
PROPERTIES_RAW_ARCHIVE_KEY = "airdna/archive/raw/daily_properties_new/"

property_data_col_mapper = {
    "Property ID": "property_id",
    "Listing Title": "listing_title",
    "Property Type": "property_type",
    "Listing Type": "listing_type",
    "Created Date": "created_date",
    "Last Scraped Date": "last_scraped_date",
    "Country": "country",
    "State": "state",
    "City": "city",
    "Zipcode": "zipcode",
    "Neighborhood": "neighborhood",
    "Metropolitan Statistical Area": "metropolitan_statistical_area",
    "Currency Native": "currency_native",
    "Average Daily Rate (USD)": "average_daily_rate_usd",
    "Average Daily Rate (Native)": "average_daily_rate_native",
    "Annual Revenue LTM (USD)": "annual_revenue_ltm_usd",
    "Annual Revenue LTM (Native)": "annual_revenue_ltm_native",
    "Occupancy Rate LTM": "occupancy_rate_ltm",
    "Number of Bookings LTM": "number_of_bookings_ltm",
    "Number of Reviews": "number_of_reviews",
    "Bedrooms": "bedrooms",
    "Bathrooms": "bathrooms",
    "Max Guests": "max_guests",
    "Calendar Last Updated": "calendar_last_updated",
    "Response Rate": "response_rate",
    "Airbnb Response Time (Text)": "response_time_min",
    "Airbnb Superhost": "superhost",
    "HomeAway Premier Partner": "homeaway_premier_partner",
    "Cancellation Policy": "cancellation_policy",
    "Security Deposit (USD)": "security_deposit_usd",
    "Security Deposit (Native)": "security_deposit_native",
    "Cleaning Fee (USD)": "cleaning_fee_usd",
    "Cleaning Fee (Native)": "cleaning_fee_native",
    "Extra People Fee (USD)": "extra_people_fee_usd",
    "Extra People Fee (Native)": "extra_people_fee_native",
    "Published Nightly Rate (USD)": "published_nightly_rate",
    "Published Monthly Rate (USD)": "published_monthly_rate",
    "Published Weekly Rate (USD)": "published_weekly_rate",
    "Check-in Time": "check_in_time",
    "Checkout Time": "checkout_time",
    "Minimum Stay": "minimum_stay",
    "Count Reservation Days LTM": "count_reservation_days_ltm",
    "Count Available Days LTM": "count_available_days_ltm",
    "Count Blocked Days LTM": "count_bloked_days_ltm",
    "Number of Photos": "number_of_photos",
    "Instantbook Enabled": "instantbook_enabled",
    "Listing URL": "listing_url",
    "Listing Main Image URL": "listing_main_image_url",
    "Listing Images": "listing_images",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Exact Location": "exact_loaction",
    "Overall Rating": "rating_overall",
    "Airbnb Communication Rating": "rating_communication",
    "Airbnb Accuracy Rating": "rating_accuracy",
    "Airbnb Cleanliness Rating": "rating_cleanliness",
    "Airbnb Checkin Rating": "rating_checkin",
    "Airbnb Location Rating": "rating_location",
    "Airbnb Value Rating": "rating_value",
    "Pets Allowed": "pets_allowed",
    "Integrated Property Manager": "integrated_property_manager",
    "Amenities": "amenities",
    "HomeAway Location Type": "homeaway_location_type",
    "Airbnb Property Plus": "airbnb_property_plus",
    "Airbnb Home Collection": "airbnb_home_collection",
    "License": "license",
    "Airbnb Property ID": "airbnb_property_id",
    "Airbnb Host ID": "host_id",
    "HomeAway Property ID": "homeaway_property_id",
    "HomeAway Property Manager ID": "homeaway_property_manager_id",
}

field_name_mapping = {
    "24hr_checkin": "24hr-checkin",
    "ac": '"ac"',
    "accessible_height_bed": "accessible_height_bed",
    "accessible_height_toilet": "accessible_height_toilet",
    "allows_pets": "allows_pets",
    "allows_smoking": "allows_smoking",
    "baby_bath": "baby_bath",
    "baby_monitor": "baby_monitor",
    "babysitter_recommendations": "babysitter_recommendations",
    "bathroom_step_free_access": "bathroom_step_free_access",
    "bathroom_wide_doorway": "bathroom_wide_doorway",
    "bathtub": "bathtub",
    "bedroom_step_free_access": "bedroom_step_free_access",
    "bedroom_wide_doorway": "bedroom_wide_doorway",
    "breakfast": "breakfast",
    "buzzer": "buzzer",
    "cable": "cable",
    "carbon_monoxide_detector": "carbon_monoxide_detector",
    "changing_table": "changing_table",
    "childrens_books_and_toys": "childrens_books_and_toys",
    "childrens_dinnerware": "childrens_dinnerware",
    "common_space_step_free_access": "common_space_step_free_access",
    "common_space_wide_doorway": "common_space_wide_doorway",
    "crib": "crib",
    "disabled_parking_spot": "disabled_parking_spot",
    "doorman": "doorman",
    "dryer": "dryer",
    "elevator": "elevator",
    "essentials": "essentials",
    "event_friendly": "event_friendly",
    "family_friendly": "family_friendly",
    "fire_extinguisher": "fire_extinguisher",
    "fireplace": "fireplace",
    "fireplace_guards": "fireplace_guards",
    "first_aid_kit": "first_aid_kit",
    "flat_smooth_pathway_to_front_door": "flat_smooth_pathway_to_front_door",
    "free_parking": "free_parking",
    "game_console": "game_console",
    "grab_rails_in_shower_and_toilet": "grab_rails_in_shower_and_toilet",
    "gym": "gym",
    "hair_dryer": "hair-dryer",
    "handheld_shower_head": "handheld_shower_head",
    "hangers": "hangers",
    "heating": "heating",
    "high_chair": "high_chair",
    "home_step_free_access": "home_step_free_access",
    "home_wide_doorway": "home_wide_doorway",
    "internet": "internet",
    "iron": "iron",
    "jacuzzi": "jacuzzi",
    "kitchen": "kitchen",
    "laptop_friendly": "laptop-friendly",
    "lock_on_bedroom_door": "lock_on_bedroom_door",
    "outlet_covers": "outlet_covers",
    "pack_n_play_travel_crib": "pack_n_play_travel_crib",
    "paid_parking": "paid_parking",
    "path_to_entrance_lit_at_night": "path_to_entrance_lit_at_night",
    "pool": "pool",
    "private_entrance": "private-entrance",
    "private_living_room": "private-living-room",
    "rollin_shower_with_bench": "rollin_shower_with_bench",
    "room_darkening_shades": "room_darkening_shades",
    "safety_card": "safety_card",
    "shampoo": "shampoo",
    "smoke_detector": "smoke_detector",
    "stair_gates": "stair_gates",
    "street_parking": "street_parking",
    "table_corner_guards": "table_corner_guards",
    "tub_with_shower_bench": "tub_with_shower_bench",
    "tv": "tv",
    "washer": "washer",
    "wheelchair_accessible": "wheelchair_accessible",
    "wide_clearance_to_bed": "wide_clearance_to_bed",
    "wide_clearance_to_shower_and_toilet": "wide_clearance_to_shower_and_toilet",
    "wide_hallway_clearance": "wide_hallway_clearance",
    "window_guards": "window_guards",
    "wireless_internet": "wireless_internet",
}

daily_properties_new_cols = [
    "property_id",
    "listing_title",
    "property_type",
    "listing_type",
    "created_date",
    "last_scraped_date",
    "country",
    "state",
    "city",
    "zipcode",
    "neighborhood",
    "metropolitan_statistical_area",
    "currency_native",
    "average_daily_rate_usd",
    "average_daily_rate_native",
    "annual_revenue_ltm_usd",
    "annual_revenue_ltm_native",
    "occupancy_rate_ltm",
    "number_of_bookings_ltm",
    "number_of_reviews",
    "bedrooms",
    "bathrooms",
    "max_guests",
    "calendar_last_updated",
    "response_rate",
    "response_time_min",
    "superhost",
    "homeaway_premier_partner",
    "cancellation_policy",
    "security_deposit_usd",
    "security_deposit_native",
    "cleaning_fee_usd",
    "cleaning_fee_native",
    "extra_people_fee_usd",
    "extra_people_fee_native",
    "published_nightly_rate",
    "published_monthly_rate",
    "published_weekly_rate",
    "check_in_time",
    "checkout_time",
    "minimum_stay",
    "count_reservation_days_ltm",
    "count_available_days_ltm",
    "count_bloked_days_ltm",
    "number_of_photos",
    "instantbook_enabled",
    "listing_url",
    "listing_main_image_url",
    "listing_images",
    "latitude",
    "longitude",
    "exact_loaction",
    "rating_overall",
    "rating_communication",
    "rating_accuracy",
    "rating_cleanliness",
    "rating_checkin",
    "rating_location",
    "rating_value",
    "pets_allowed",
    "integrated_property_manager",
    "amenities",
    "homeaway_location_type",
    "airbnb_property_plus",
    "airbnb_home_collection",
    "license",
    "airbnb_property_id",
    "host_id",
    "homeaway_property_id",
    "homeaway_property_manager_id",
    "report_date",
    "parsed_amenity",
]

daily_properties_new_latest_cols = [
    "property_id",
    "listing_title",
    "property_type",
    "listing_type",
    "created_date",
    "last_scraped_date",
    "country",
    "state",
    "city",
    "zipcode",
    "neighborhood",
    "metropolitan_statistical_area",
    "currency_native",
    "average_daily_rate_usd",
    "average_daily_rate_native",
    "annual_revenue_ltm_usd",
    "annual_revenue_ltm_native",
    "occupancy_rate_ltm",
    "number_of_bookings_ltm",
    "number_of_reviews",
    "bedrooms",
    "bathrooms",
    "max_guests",
    "calendar_last_updated",
    "response_rate",
    "response_time_min",
    "superhost",
    "homeaway_premier_partner",
    "cancellation_policy",
    "security_deposit_usd",
    "security_deposit_native",
    "cleaning_fee_usd",
    "cleaning_fee_native",
    "extra_people_fee_usd",
    "extra_people_fee_native",
    "published_nightly_rate",
    "published_monthly_rate",
    "published_weekly_rate",
    "check_in_time",
    "checkout_time",
    "minimum_stay",
    "count_reservation_days_ltm",
    "count_available_days_ltm",
    "count_bloked_days_ltm",
    "number_of_photos",
    "instantbook_enabled",
    "listing_url",
    "listing_main_image_url",
    "listing_images",
    "latitude",
    "longitude",
    "exact_loaction",
    "rating_overall",
    "rating_communication",
    "rating_accuracy",
    "rating_cleanliness",
    "rating_checkin",
    "rating_location",
    "rating_value",
    "pets_allowed",
    "integrated_property_manager",
    "amenities",
    "homeaway_location_type",
    "airbnb_property_plus",
    "airbnb_home_collection",
    "license",
    "airbnb_property_id",
    "host_id",
    "homeaway_property_id",
    "homeaway_property_manager_id",
    "report_date",
    "snapshot_date",
    "parsed_amenity",
]

spark = SparkSession.builder.getOrCreate()

field_name = []
amenity_list = []
for k, v in field_name_mapping.items():
    amenity_list.append(v)
    field_name.append(k)

schema = StructType([StructField(name, BooleanType(), True) for name in (field_name)])


# Helper functions
def copy_to_snowflake(dataset, table_name, options):
    dataset.write.format("net.snowflake.spark.snowflake").options(**options).option(
        "dbtable", table_name
    ).mode("append").save()


extract_amenity = (
    lambda amenities, amenity: True
    if amenities is not None and amenities.find(amenity) != -1
    else False
)


def get_amenity_status(amenities):
    return tuple([extract_amenity(amenities, amenity) for amenity in amenity_list])


def get_property_city(file_name):
    regex_list = [
        "sonder_(.*)_property_extended",
        "sonder\d_(.*)_property_extended",
        "sonder_\d_(.*)_property_extended",
    ]
    for city_regex in regex_list:
        res = re.search(city_regex, file_name)
        if res is not None:
            return res.group(1)
    return None


def get_property_report_date(file_name):
    res = re.search("property_extended_(.*).csv", file_name)
    if res is None:
        return None
    else:
        return datetime.datetime.strptime(res.group(1), "%Y-%m-%d").date()


def filter_empty_markets(df):
    empty_markets = df.where(df.market.isNull())
    empty_markets_list = empty_markets.select("file_path").collect()
    df = df.where(df.market.isNotNull())

    return (df, empty_markets_list)


def get_all_received_markets(df):
    markets = df.select("market").distinct().collect()
    ret = set()
    for m in markets:
        ret.add(m["market"])

    return ret


def get_subscribed_properties(df, markets):
    df = df.where(df.market.isin(markets))
    paths = df.select("file_path", "report_date", "market").distinct().collect()
    return df, paths


def archive_file(paths):
    for path in paths:
        archive_key = (
            PROPERTIES_RAW_ARCHIVE_KEY
            + str(path["report_date"])
            + "/"
            + path["file_path"].split("/")[-1]
        )
        if not testing:
            logger.info(f"Parsing {path['file_path']}")
            res = urlparse(path["file_path"])
            logger.info(f"scheme = {res.scheme}, bucket = {res.netloc}, path = {res.path}")

            # remove the beginning '/'"
            source_file_key = res.path[1:]
            s3.copy_object(source_file_key, archive_key, s3_bucket, s3_bucket)
            s3.delete_objects(s3_bucket, source_file_key)
            logger.info("Move {} to {}".format(path["file_path"], archive_key))


def create_latest_properties_df(df, airdna_dwh_connection):
    query = f"select * from {database}.{airdna_schema}.{property_latest_table_name}"
    property_snapshot = (
        spark.read.format("net.snowflake.spark.snowflake")
        .options(**airdna_dwh_connection)
        .option("query", query)
        .load()
    )

    property_snapshot = property_snapshot.withColumn(
        "parsed_amenity", from_json(F.col("parsed_amenity"), schema)
    )

    property_snapshot = property_snapshot.toDF(*[c.lower() for c in property_snapshot.columns])
    max_property = df.select(*[F.col(c.name).cast(c.dataType) for c in property_snapshot.schema])

    daily_properties_new_latest = max_property.union(property_snapshot)

    # to deal with ties within window partitions, a tiebreaker column is added
    window = Window.partitionBy("property_id").orderBy(F.col("report_date").desc())
    daily_properties_new_latest = daily_properties_new_latest.withColumn(
        "rank", F.row_number().over(window)
    )
    daily_properties_new_latest = daily_properties_new_latest.where(
        daily_properties_new_latest.rank == 1
    )

    return daily_properties_new_latest


def read_from_snowflake(connection, sql):
    df = (
        spark.read.format("net.snowflake.spark.snowflake")
        .options(**connection)
        .option("query", sql)
        .load()
    )

    return df


def save_df_to_snowflake(daily_properties_new, daily_properties_new_latest, sf_options):
    daily_properties_new = daily_properties_new.select(*daily_properties_new_cols)
    daily_properties_new_latest = daily_properties_new_latest.select(
        daily_properties_new_latest_cols
    )

    # get the data for the market and report_date in daily_properties_new
    report_dates = daily_properties_new.select("report_date").distinct().collect()

    city = daily_properties_new.select("city").distinct().collect()

    city_arr = [f"'{i['city']}'" for i in city]
    city_str = ",".join(city_arr)

    report_dates_arr = [f"'{i['report_date']}'" for i in report_dates]
    report_dates_str = ",".join(report_dates_arr)

    count_query = f"select count(*) from {database}.{airdna_schema}.{property_table_name} where report_date in ({report_dates_str})"

    try:
        connection = engine.connect()
        results = connection.execute(count_query)
        r = results.fetchone()
        count = r[0]
    except Exception as e:
        logger.error(str(e))
        raise e
    finally:
        connection.close()
        engine.dispose()

    # create a staging table to work on so that existing table won't be affected
    create_staging_sql = f"create or replace table {database}.{airdna_schema}.{property_table_name}_staging clone {database}.{airdna_schema}.{property_table_name} copy grants"
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(sf_options, create_staging_sql)

    logger.info(f"count of properties for report dates {report_dates_str}")

    # If the same cities and report_dates have been ingested before, we need to dedup them
    if count > 0:
        logger.info(
            f"\n\nData already exists in {database}.{airdna_schema}.{property_table_name} for {report_dates_str}: count = {count}"
        )

        # query data from final table, dedup and append to staging table
        query = f"select * from {database}.{airdna_schema}.{property_table_name} where report_date in ({report_dates_str})"
        sf_data = read_from_snowflake(sf_options, query)

        sf_data = sf_data.withColumn("parsed_amenity", from_json(F.col("parsed_amenity"), schema))

        sf_data = sf_data.toDF(*[c.lower() for c in sf_data.columns])
        daily_properties_new = daily_properties_new.select(
            *[F.col(c.name).cast(c.dataType) for c in sf_data.schema]
        )

        sf_data.groupBy(["city", "report_date"]).count().orderBy(["report_date", "city"]).show(300)

        # remove those data in staging table
        remove_sql = f"delete from {database}.{airdna_schema}.{property_table_name}_staging where report_date in ({report_dates_str})"
        spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(sf_options, remove_sql)

        # add a "marker" to break tie
        sf_data = sf_data.withColumn("marker", F.lit(0))
        daily_properties_new = daily_properties_new.withColumn("marker", F.lit(1))

        combined_df = sf_data.union(daily_properties_new)
        window = Window.partitionBy("property_id", "report_date").orderBy(F.col("marker").desc())

        combined_df = combined_df.withColumn("rank", F.row_number().over(window))
        combined_df = combined_df.where(combined_df.rank == 1).select(*daily_properties_new_cols)

        combined_df.groupBy(["city", "report_date"]).count().orderBy(["report_date", "city"]).show(
            300
        )
        copy_to_snowflake(combined_df, f"{property_table_name}_staging", sf_options)
    else:
        copy_to_snowflake(daily_properties_new, f"{property_table_name}_staging", sf_options)

    # Swap tables
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"alter table if exists {database}.{airdna_schema}.{property_table_name}_staging swap with {database}.{airdna_schema}.{property_table_name};",
    )

    # create staging latest table
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"create or replace table {database}.{airdna_schema}.{property_latest_table_name}_staging like {database}.{airdna_schema}.{property_latest_table_name} copy grants",
    )

    copy_to_snowflake(
        daily_properties_new_latest, f"{property_latest_table_name}_staging", sf_options
    )

    # Swap tables
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"alter table if exists {database}.{airdna_schema}.{property_latest_table_name}_staging swap with {database}.{airdna_schema}.{property_latest_table_name};",
    )


def load_into_df():
    load_csv = spark.read.csv(
        f"s3://{s3_bucket}/{PROPERTIES_WORKING_KEY}",
        header=True,
        quote='"',
        escape='"',
        multiLine=True,
    )
    load_csv = load_csv.select(
        [F.col(c).alias(property_data_col_mapper.get(c, c)) for c in load_csv.columns]
    )
    load_csv = load_csv.withColumn("file_path", input_file_name())
    load_csv = load_csv.withColumn("market", get_property_city_udf(load_csv.file_path))
    load_csv = load_csv.withColumn("report_date", get_property_report_date_udf(load_csv.file_path))
    load_csv = load_csv.withColumn("snapshot_date", load_csv.report_date)
    load_csv = load_csv.withColumn("parsed_amenity", get_amenity_status_udf(load_csv.amenities))
    load_csv = load_csv.withColumn("amenity", load_csv.parsed_amenity)
    load_csv = load_csv.withColumn("business_ready", F.lit(None).cast(BooleanType()))
    load_csv = load_csv.withColumn("last_scraped_date", F.to_date(F.col("last_scraped_date")))

    load_csv = load_csv.dropDuplicates(subset=["report_date", "property_id", "city"])

    load_csv = load_csv.filter(~F.isnull("property_id"))

    return load_csv


def save_data_to_S3(df):
    # read from the curated data location
    existing_df = spark.read.parquet(PROPERTIES_CURATED_KEY)
    df = df.select([F.col(c.name) for c in existing_df.schema])

    rs = df.select("report_date").distinct().collect()

    report_dates = []
    for r in rs:
        report_dates.append(str(r[0]))

    existing_df = existing_df.where(existing_df.report_date.isin(report_dates))
    existing_df = existing_df.withColumn("marker", F.lit(0))
    df = df.withColumn("marker", F.lit(1))

    df = existing_df.union(df)

    window = Window.partitionBy("property_id", "report_date").orderBy(F.col("marker").desc())
    df = df.withColumn("rank", F.row_number().over(window))
    df = df.where(df.rank == 1).select([F.col(c.name) for c in existing_df.schema])
    df = df.drop("marker")
    df = df.repartition(2)
    df.write.parquet(PROPERTIES_CURATED_KEY, mode="overwrite", partitionBy=("report_date"))


def gather_stats(df):
    df = df.withColumn("days_since_last_scraped", F.datediff(df.report_date, df.last_scraped_date))

    days_since_last_scraped = df.groupBy("file_path", "days_since_last_scraped").count()

    days_since_last_scraped_count = (
        days_since_last_scraped.groupby("file_path")
        .agg(F.collect_list(F.struct("days_since_last_scraped", "count")))
        .withColumnRenamed(
            "collect_list(struct(days_since_last_scraped, count))", "days_since_last_scraped"
        )
    )

    log = df.groupBy("file_path", "city", "report_date").count()

    log_final = (
        log.join(days_since_last_scraped_count, "file_path")
        .withColumn("data", F.to_json(F.struct("days_since_last_scraped")))
        .drop("days_since_last_scraped")
    )
    log_final = log_final.withColumn("last_run", F.current_timestamp())
    log_final = log_final.withColumn("last_run_ts", log_final.last_run.cast("long"))

    log_final = log_final.withColumn("snapshot_date", log_final.report_date).withColumnRenamed(
        "count", "record_count"
    )

    output = [
        "file_type",
        "snapshot_date",
        "report_date",
        "record_count",
        "city",
        "data",
        "last_run",
        "last_run_ts",
    ]
    log_final = log_final.withColumn("file_type", F.lit("daily_properties")).select(output)

    return log_final


get_property_city_udf = F.udf(get_property_city, StringType())
get_property_report_date_udf = F.udf(get_property_report_date, DateType())
get_amenity_status_udf = F.udf(get_amenity_status, schema)

query = f"select distinct name from {database}.airdna_monitoring.{market_table_name} where file_type='daily_properties'"

city_list = set()

airdna_dwh_connection = dict(
    sfUrl="yq44389.us-east-1.snowflakecomputing.com",
    sfUser=database_user,
    sfPassword=database_password,
    sfDatabase=database,
    sfSchema=airdna_schema,
    sfWarehouse=warehouse,
    sfRole=role,
)

airdna_dwh_monitoring_connection = dict(
    sfUrl="yq44389.us-east-1.snowflakecomputing.com",
    sfUser=database_user,
    sfPassword=database_password,
    sfDatabase=database,
    sfSchema=airdna_monitoring_schema,
    sfWarehouse=warehouse,
    sfRole=role,
)

sf_options = dict(
    sfUrl="yq44389.us-east-1.snowflakecomputing.com",
    sfAccount="yq44389.us-east-1",
    sfUser=database_user,
    sfPassword=database_password,
    sfDatabase=database,
    sfSchema=airdna_schema,
    sfWarehouse=warehouse,
    sfRole=role,
)

engine = create_engine(
    URL(
        account=sf_options["sfAccount"],
        user=sf_options["sfUser"],
        password=sf_options["sfPassword"],
        warehouse=sf_options["sfWarehouse"],
        role=sf_options["sfRole"],
    )
)

try:
    connection = engine.connect()
    results = connection.execute(query)
    for r in results:
        city_list.add(r[0])
except Exception as e:
    logger.info(str(e))
    raise
finally:
    connection.close()
    engine.dispose()

logger.info(city_list)

all_properties_files = s3.list_keys(s3_bucket, PROPERTIES_WORKING_KEY)
if all_properties_files and PROPERTIES_WORKING_KEY in all_properties_files:
    all_properties_files.remove(PROPERTIES_WORKING_KEY)

if not all_properties_files:
    logger.info(f"No files under s3://{s3_bucket}/{PROPERTIES_WORKING_KEY}")
    exit(0)

# # load data
daily_properties_new = load_into_df()

# capture empty markets, if any
daily_properties_new, empty_markets_list = filter_empty_markets(daily_properties_new)

# Get all the markets in received files
all_received_markets = get_all_received_markets(daily_properties_new)

# only get subscribed markets
daily_properties_new, loaded_files = get_subscribed_properties(daily_properties_new, city_list)

# get the latest properties
daily_properties_new_latest = create_latest_properties_df(
    daily_properties_new, airdna_dwh_connection
)

loaded_markets = [file[2] for file in loaded_files]
loaded_market_files = [{"file_path": file[0], "report_date": file[1]} for file in loaded_files]
logger.info(loaded_markets)
logger.info(loaded_market_files)

# # immediately stop if there're unparsed markets. Markets could be unparsed for different reasons
# # Instead of trying to figure out which one parsed or not, stop to investigate the cause first.
if empty_markets_list:
    msg = f"The following markets failed to load or appear to be missing: {empty_markets_list}. An empty file name indicates spark failed to parse the file name. Stop and investigate immediately"

    raise Exception(msg)

try:

    if daily_properties_new.count() > 0:

        save_df_to_snowflake(daily_properties_new, daily_properties_new_latest, sf_options)
        if not testing:
            save_data_to_S3(daily_properties_new)

        # gather stats
        log_data = gather_stats(daily_properties_new)

        # save the stats
        copy_to_snowflake(log_data, log_data_history_table_name, airdna_dwh_monitoring_connection)

        # move files to the archive directory;
        # only archive the subscribed markets since the non subscribed markets are not
        # imported until it is inserted into dwh.airdna_monitoring.market table
        archive_file(loaded_market_files)

        unsubscribed_market = all_received_markets - city_list

        if unsubscribed_market:
            statements = [
                f"insert into {database}.airdna_monitoring.markets (file_type, name) values('daily_properties', '{market}');"
                for market in unsubscribed_market
            ]
            raise Exception(
                f"""The following markets are not subscribed and hence not loaded: {unsubscribed_market}. Subscribed markets have been uploaded. Please run the following statements
      to add them to the db table: {statements}"""
            )

    else:
        logger.info("No data in the files received")


except Exception as e:
    raise
