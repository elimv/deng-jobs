import argparse
import json
import logging
import os
import pyspark.sql.functions as F
import re
from dengbase.aws.s3_hook import S3Hook
from dengbase.aws.secrets_manager import SecretsManager
from pyspark.sql import Row, SparkSession, Window
from pyspark.sql.functions import from_json, input_file_name
from pyspark.sql.types import *
from snowflake.sqlalchemy import URL
from sqlalchemy import create_engine
from urllib.parse import urlparse

os.environ["PYSPARK_PYTHON"] = "./environment/bin/python"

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

s3hook = S3Hook()
secrets_manager = SecretsManager()
secret = json.loads(secrets_manager.get_secret("prod/ally/env"))
database_user = secret.get("SNOWFLAKE_USER")
database_password = secret.get("SNOWFLAKE_PASSWORD")


logger.info(f"Using database: {database} and s3 bucket: {s3_bucket}")

airdna_schema = "airdna"
airdna_monitoring_schema = "airdna_monitoring"
extended_property_table_name = "extended_properties"
extended_property_latest_table_name = "extended_properties_latest"
market_table_name = "markets"
log_data_history_table_name = "data_job_history"

# Move the secrets to env variables when migrating this job to pronto.
# For now, deciding to use keep it this way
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

# JUST PROPERTY
EXTENDED_PROPERTIES_WORKING_KEY = f"airdna/working/monthly_extended_properties/"
EXTENDED_PROPERTIES_CURATED_KEY = (
    f"s3://{s3_bucket}/airdna/test_curated/monthly_extended_properties/"
)
EXTENDED_PROPERTIES_RAW_ARCHIVE_KEY = f"airdna/archive/raw/monthly_extended_properties/"

spark = SparkSession.builder.getOrCreate()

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
    "Published Nightly Rate (USD)": "published_nightly_rate_usd",
    "Published Monthly Rate (USD)": "published_monthly_rate_usd",
    "Published Weekly Rate (USD)": "published_weekly_rate_usd",
    "Check-in Time": "check_in_time",
    "Checkout Time": "checkout_time",
    "Minimum Stay": "minimum_stay",
    "Count Reservation Days LTM": "count_reservation_days_ltm",
    "Count Available Days LTM": "count_available_days_ltm",
    "Count Blocked Days LTM": "count_blocked_days_ltm",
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
    "Host ID": "host_id",
    "HomeAway Property ID": "homeaway_property_id",
    "HomeAway Property Manager ID": "homeaway_property_manager_id",
    "Business Ready": "business_ready",
}

field_name_mapping = {
    "amenity_24hr_checkin": "24hr-checkin",
    "amenity_ac": '"ac"',
    "amenity_accessible_height_bed": "accessible_height_bed",
    "amenity_accessible_height_toilet": "accessible_height_toilet",
    "amenity_allows_pets": "allows_pets",
    "amenity_allows_smoking": "allows_smoking",
    "amenity_baby_bath": "baby_bath",
    "amenity_baby_monitor": "baby_monitor",
    "amenity_babysitter_recommendations": "babysitter_recommendations",
    "amenity_bathroom_step_free_access": "bathroom_step_free_access",
    "amenity_bathroom_wide_doorway": "bathroom_wide_doorway",
    "amenity_bathtub": "bathtub",
    "amenity_bedroom_step_free_access": "bedroom_step_free_access",
    "amenity_bedroom_wide_doorway": "bedroom_wide_doorway",
    "amenity_breakfast": "breakfast",
    "amenity_buzzer": "buzzer",
    "amenity_cable": "cable",
    "amenity_carbon_monoxide_detector": "carbon_monoxide_detector",
    "amenity_changing_table": "changing_table",
    "amenity_childrens_books_and_toys": "childrens_books_and_toys",
    "amenity_childrens_dinnerware": "childrens_dinnerware",
    "amenity_common_space_step_free_access": "common_space_step_free_access",
    "amenity_common_space_wide_doorway": "common_space_wide_doorway",
    "amenity_crib": "crib",
    "amenity_disabled_parking_spot": "disabled_parking_spot",
    "amenity_doorman": "doorman",
    "amenity_dryer": "dryer",
    "amenity_elevator": "elevator",
    "amenity_essentials": "essentials",
    "amenity_event_friendly": "event_friendly",
    "amenity_family_friendly": "family_friendly",
    "amenity_fire_extinguisher": "fire_extinguisher",
    "amenity_fireplace": "fireplace",
    "amenity_fireplace_guards": "fireplace_guards",
    "amenity_first_aid_kit": "first_aid_kit",
    "amenity_flat_smooth_pathway_to_front_door": "flat_smooth_pathway_to_front_door",
    "amenity_free_parking": "free_parking",
    "amenity_game_console": "game_console",
    "amenity_grab_rails_in_shower_and_toilet": "grab_rails_in_shower_and_toilet",
    "amenity_gym": "gym",
    "amenity_hair_dryer": "hair-dryer",
    "amenity_handheld_shower_head": "handheld_shower_head",
    "amenity_hangers": "hangers",
    "amenity_heating": "heating",
    "amenity_high_chair": "high_chair",
    "amenity_home_step_free_access": "home_step_free_access",
    "amenity_home_wide_doorway": "home_wide_doorway",
    "amenity_internet": "internet",
    "amenity_iron": "iron",
    "amenity_jacuzzi": "jacuzzi",
    "amenity_kitchen": "kitchen",
    "amenity_laptop_friendly": "laptop-friendly",
    "amenity_lock_on_bedroom_door": "lock_on_bedroom_door",
    "amenity_outlet_covers": "outlet_covers",
    "amenity_pack_n_play_travel_crib": "pack_n_play_travel_crib",
    "amenity_paid_parking": "paid_parking",
    "amenity_path_to_entrance_lit_at_night": "path_to_entrance_lit_at_night",
    "amenity_pool": "pool",
    "amenity_private_entrance": "private-entrance",
    "amenity_private_living_room": "private-living-room",
    "amenity_rollin_shower_with_bench": "rollin_shower_with_bench",
    "amenity_room_darkening_shades": "room_darkening_shades",
    "amenity_safety_card": "safety_card",
    "amenity_shampoo": "shampoo",
    "amenity_smoke_detector": "smoke_detector",
    "amenity_stair_gates": "stair_gates",
    "amenity_street_parking": "street_parking",
    "amenity_table_corner_guards": "table_corner_guards",
    "amenity_tub_with_shower_bench": "tub_with_shower_bench",
    "amenity_tv": "tv",
    "amenity_washer": "washer",
    "amenity_wheelchair_accessible": "wheelchair_accessible",
    "amenity_wide_clearance_to_bed": "wide_clearance_to_bed",
    "amenity_wide_clearance_to_shower_and_toilet": "amenity_wide_clearance_to_shower_and_toilet",
    "amenity_wide_hallway_clearance": "wide_hallway_clearance",
    "amenity_window_guards": "window_guards",
    "amenity_wireless_internet": "wireless_internet",
}

extended_properties_new_cols = [
    "property_id",
    "host_id",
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
    "cancellation_policy",
    "security_deposit_usd",
    "security_deposit_native",
    "cleaning_fee_usd",
    "cleaning_fee_native",
    "extra_people_fee_usd",
    "extra_people_fee_native",
    "published_nightly_rate_usd",
    "published_monthly_rate_usd",
    "published_weekly_rate_usd",
    "check_in_time",
    "checkout_time",
    "minimum_stay",
    "count_reservation_days_ltm",
    "count_available_days_ltm",
    "count_blocked_days_ltm",
    "number_of_photos",
    "business_ready",
    "instantbook_enabled",
    "listing_url",
    "listing_main_image_url",
    "listing_images",
    "latitude",
    "longitude",
    "rating_overall",
    "rating_communication",
    "rating_accuracy",
    "rating_cleanliness",
    "rating_checkin",
    "rating_location",
    "rating_value",
    "amenity_kitchen",
    "amenity_internet",
    "amenity_tv",
    "amenity_heating",
    "amenity_ac",
    "amenity_washer",
    "amenity_dryer",
    "amenity_free_parking",
    "amenity_wireless_internet",
    "amenity_cable",
    "amenity_breakfast",
    "amenity_allows_pets",
    "amenity_family_friendly",
    "amenity_event_friendly",
    "amenity_allows_smoking",
    "amenity_wheelchair_accessible",
    "amenity_elevator",
    "amenity_fireplace",
    "amenity_buzzer",
    "amenity_doorman",
    "amenity_pool",
    "amenity_jacuzzi",
    "amenity_gym",
    "amenity_bedroom_step_free_access",
    "amenity_bathroom_step_free_access",
    "amenity_home_step_free_access",
    "amenity_common_space_step_free_access",
    "amenity_bedroom_wide_doorway",
    "amenity_home_wide_doorway",
    "amenity_bathroom_wide_doorway",
    "amenity_changing_table",
    "amenity_childrens_books_and_toys",
    "amenity_iron",
    "amenity_common_space_wide_doorway",
    "amenity_wide_clearance_to_shower_and_toilet",
    "amenity_fireplace_guards",
    "amenity_accessible_height_toilet",
    "amenity_private_living_room",
    "amenity_childrens_dinnerware",
    "amenity_fire_extinguisher",
    "amenity_bathtub",
    "amenity_flat_smooth_pathway_to_front_door",
    "amenity_crib",
    "amenity_street_parking",
    "amenity_table_corner_guards",
    "amenity_shampoo",
    "amenity_laptop_friendly",
    "amenity_carbon_monoxide_detector",
    "amenity_private_entrance",
    "amenity_grab_rails_in_shower_and_toilet",
    "amenity_stair_gates",
    "amenity_window_guards",
    "amenity_safety_card",
    "amenity_smoke_detector",
    "amenity_tub_with_shower_bench",
    "amenity_game_console",
    "amenity_pack_n_play_travel_crib",
    "amenity_wide_hallway_clearance",
    "amenity_lock_on_bedroom_door",
    "amenity_room_darkening_shades",
    "amenity_outlet_covers",
    "amenity_handheld_shower_head",
    "amenity_baby_bath",
    "amenity_wide_clearance_to_bed",
    "amenity_paid_parking",
    "amenity_accessible_height_bed",
    "amenity_disabled_parking_spot",
    "amenity_baby_monitor",
    "amenity_rollin_shower_with_bench",
    "amenity_first_aid_kit",
    "amenity_path_to_entrance_lit_at_night",
    "amenity_hair_dryer",
    "amenity_essentials",
    "amenity_24hr_checkin",
    "amenity_babysitter_recommendations",
    "amenity_high_chair",
    "amenity_hangers",
    "report_date",
]

extended_properties_new_latest_cols = [
    "property_id",
    "host_id",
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
    "cancellation_policy",
    "security_deposit_usd",
    "security_deposit_native",
    "cleaning_fee_usd",
    "cleaning_fee_native",
    "extra_people_fee_usd",
    "extra_people_fee_native",
    "published_nightly_rate_usd",
    "published_monthly_rate_usd",
    "published_weekly_rate_usd",
    "check_in_time",
    "checkout_time",
    "minimum_stay",
    "count_reservation_days_ltm",
    "count_available_days_ltm",
    "count_blocked_days_ltm",
    "number_of_photos",
    "business_ready",
    "instantbook_enabled",
    "listing_url",
    "listing_main_image_url",
    "listing_images",
    "latitude",
    "longitude",
    "rating_overall",
    "rating_communication",
    "rating_accuracy",
    "rating_cleanliness",
    "rating_checkin",
    "rating_location",
    "rating_value",
    "amenity_kitchen",
    "amenity_internet",
    "amenity_tv",
    "amenity_heating",
    "amenity_ac",
    "amenity_washer",
    "amenity_dryer",
    "amenity_free_parking",
    "amenity_wireless_internet",
    "amenity_cable",
    "amenity_breakfast",
    "amenity_allows_pets",
    "amenity_family_friendly",
    "amenity_event_friendly",
    "amenity_allows_smoking",
    "amenity_wheelchair_accessible",
    "amenity_elevator",
    "amenity_fireplace",
    "amenity_buzzer",
    "amenity_doorman",
    "amenity_pool",
    "amenity_jacuzzi",
    "amenity_gym",
    "amenity_bedroom_step_free_access",
    "amenity_bathroom_step_free_access",
    "amenity_home_step_free_access",
    "amenity_common_space_step_free_access",
    "amenity_bedroom_wide_doorway",
    "amenity_home_wide_doorway",
    "amenity_bathroom_wide_doorway",
    "amenity_changing_table",
    "amenity_childrens_books_and_toys",
    "amenity_iron",
    "amenity_common_space_wide_doorway",
    "amenity_wide_clearance_to_shower_and_toilet",
    "amenity_fireplace_guards",
    "amenity_accessible_height_toilet",
    "amenity_private_living_room",
    "amenity_childrens_dinnerware",
    "amenity_fire_extinguisher",
    "amenity_bathtub",
    "amenity_flat_smooth_pathway_to_front_door",
    "amenity_crib",
    "amenity_street_parking",
    "amenity_table_corner_guards",
    "amenity_shampoo",
    "amenity_laptop_friendly",
    "amenity_carbon_monoxide_detector",
    "amenity_private_entrance",
    "amenity_grab_rails_in_shower_and_toilet",
    "amenity_stair_gates",
    "amenity_window_guards",
    "amenity_safety_card",
    "amenity_smoke_detector",
    "amenity_tub_with_shower_bench",
    "amenity_game_console",
    "amenity_pack_n_play_travel_crib",
    "amenity_wide_hallway_clearance",
    "amenity_lock_on_bedroom_door",
    "amenity_room_darkening_shades",
    "amenity_outlet_covers",
    "amenity_handheld_shower_head",
    "amenity_baby_bath",
    "amenity_wide_clearance_to_bed",
    "amenity_paid_parking",
    "amenity_accessible_height_bed",
    "amenity_disabled_parking_spot",
    "amenity_baby_monitor",
    "amenity_rollin_shower_with_bench",
    "amenity_first_aid_kit",
    "amenity_path_to_entrance_lit_at_night",
    "amenity_hair_dryer",
    "amenity_essentials",
    "amenity_24hr_checkin",
    "amenity_babysitter_recommendations",
    "amenity_high_chair",
    "amenity_hangers",
    "report_date",
    "snapshot_date",
]

field_name = []
amenity_list = []
for k, v in field_name_mapping.items():
    amenity_list.append(v)
    field_name.append(k)

schema = StructType([StructField(name, BooleanType(), True) for name in (field_name)])


def copy_to_snowflake(dataset, table_name, options):
    return (
        dataset.write.format("snowflake")
        .options(**options)
        .option("dbtable", table_name)
        .mode("append")
        .save()
    )


extract_amenity = (
    lambda amenities, amenity: True
    if amenities is not None and amenities.find(amenity) != -1
    else False
)


def get_amenity_status(amenities):
    return tuple([extract_amenity(amenities, amenity) for amenity in amenity_list])


def get_property_city(file_path):
    file_name = file_path.split("/")[-1]
    # Per conversation with Tim@AirDNA, for the initial file from a newly subsribed market, the file doesn't have the 1Month in the file name
    regex_list = ["([^-]*)-([^_]*)_.*Property_Extended_Match_(.*).csv"]
    for regex in regex_list:
        res = re.search(regex, file_name)
        if res is not None:
            city = res.group(2).replace("-", "")
            return city
    return None


def get_property_report_date(file_name):
    regex_list = [".*Property_Extended_Match_(.*).csv"]
    for regex in regex_list:
        res = re.search(regex, file_name)
        if res is not None:
            # return str(datetime.datetime.strptime(res.group(1), '%Y-%m-%d').date())
            return str(res.group(1))
    return None


def get_all_received_markets(df):
    markets = df.select("market").distinct().collect()
    ret = set()
    for m in markets:
        ret.add(m["market"])

    return ret


def load_into_df():
    load_csv = spark.read.csv(
        f"s3://{s3_bucket}/{EXTENDED_PROPERTIES_WORKING_KEY}",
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
    load_csv = load_csv.filter(~F.isnull("property_id"))

    # This is different from daily properties because monthly properties doesn't have a parsed_amenity column
    # but have the amenities unpacked into columns, whereas daily properties have all amenities in json format
    load_csv = load_csv.select("*", "parsed_amenity.*")

    return load_csv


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

    log_final = days_since_last_scraped_count.withColumn(
        "data", F.to_json(F.struct("days_since_last_scraped"))
    ).drop("days_since_last_scraped")

    log = df.groupBy("file_path", "city", "report_date").count()
    log_final = log.join(log_final, "file_path")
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
    log_final = log_final.withColumn("file_type", F.lit("monthly_extended_properties")).select(
        output
    )

    return log_final


def merge_with_existing(df):
    query = f"select * from {database}.{airdna_schema}.{extended_property_table_name}"

    existing_df = spark.read.format("snowflake").options(**sf_options).option("query", query).load()

    existing_df = existing_df.toDF(*[c.lower() for c in existing_df.columns])

    existing_df.groupBy(["city", "report_date"]).count().orderBy(["report_date", "city"]).show(300)

    df = df.select(*[F.col(c.name).cast(c.dataType) for c in existing_df.schema])

    existing_df = existing_df.withColumn("ds_marker", F.lit(0))
    df = df.withColumn("ds_marker", F.lit(1))

    return_df = existing_df.union(df)

    window = Window.partitionBy("property_id", "report_date").orderBy(F.col("ds_marker").desc())
    return_df = return_df.withColumn("rank", F.row_number().over(window))
    return_df = return_df.where(return_df.rank == 1).select(extended_properties_new_cols)

    return_df.groupBy(["city", "report_date"]).count().orderBy(["report_date", "city"]).show(300)

    return return_df


def archive_file(paths):
    for path in paths:
        archive_key = (
            EXTENDED_PROPERTIES_RAW_ARCHIVE_KEY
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
            s3hook.copy_object(
                source_file_key.replace("%20", " "),
                archive_key.replace("%20", " "),
                s3_bucket,
                s3_bucket,
            )
            s3hook.delete_objects(s3_bucket, source_file_key)
            logger.info("Move {} to {}".format(path["file_path"], archive_key))


def create_latest_properties_df(df, airdna_dwh_connection):
    query = f"select * from {database}.{airdna_schema}.{extended_property_latest_table_name}"

    extended_property_snapshot = (
        spark.read.format("snowflake")
        .options(**airdna_dwh_connection)
        .option("query", query)
        .load()
    )

    extended_property_snapshot = extended_property_snapshot.toDF(
        *[c.lower() for c in extended_property_snapshot.columns]
    )

    max_extended_property = df.select(
        *[F.col(c.name).cast(c.dataType) for c in extended_property_snapshot.schema]
    )
    max_extended_property = max_extended_property.select(extended_properties_new_latest_cols)
    extended_properties_new_latest = max_extended_property.union(extended_property_snapshot)

    window = Window.partitionBy("property_id").orderBy(F.col("report_date").desc())
    extended_properties_new_latest = extended_properties_new_latest.withColumn(
        "rank", F.row_number().over(window)
    )
    extended_properties_new_latest = extended_properties_new_latest.where(
        extended_properties_new_latest.rank == 1
    )

    return extended_properties_new_latest


def filter_empty_markets(df):
    empty_markets = df.where(df.market.isNull())
    empty_markets_list = empty_markets.select("file_path").distinct().collect()
    df = df.where(df.market.isNotNull())

    return (df, empty_markets_list)


def get_subscribed_properties(df, markets):
    df = df.where(df.market.isin(markets))
    paths = df.select("file_path", "report_date", "market").distinct().collect()

    return df, paths


def save_df_to_snowflake(monthly_properties_new, monthly_properties_new_latest, sf_options):
    monthly_properties_new = monthly_properties_new.select(extended_properties_new_cols)
    monthly_properties_new_latest = monthly_properties_new_latest.select(
        extended_properties_new_latest_cols
    )

    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"create or replace table {database}.{airdna_schema}.{extended_property_table_name}_staging like {database}.{airdna_schema}.{extended_property_table_name} copy grants",
    )

    copy_to_snowflake(monthly_properties_new, f"{extended_property_table_name}_staging", sf_options)

    # Swap tables
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"alter table if exists {database}.{airdna_schema}.{extended_property_table_name}_staging swap with {database}.{airdna_schema}.{extended_property_table_name};",
    )

    # Don't drop in case we need to revert
    # spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(sf_options, f"drop table {database}.{airdna_schema}.{extended_property_table_name}_staging")

    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"create or replace table {database}.{airdna_schema}.{extended_property_latest_table_name}_staging like {database}.{airdna_schema}.{extended_property_latest_table_name} copy grants",
    )

    copy_to_snowflake(
        monthly_properties_new_latest, f"{extended_property_latest_table_name}_staging", sf_options
    )

    # Swap tables
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"alter table if exists {database}.{airdna_schema}.{extended_property_latest_table_name}_staging swap with {database}.{airdna_schema}.{extended_property_latest_table_name};",
    )

    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"drop table {database}.{airdna_schema}.{extended_property_latest_table_name}_staging",
    )


def get_all_properties_files():

    properties_files = s3hook.list_keys(s3_bucket, EXTENDED_PROPERTIES_WORKING_KEY)
    if properties_files and EXTENDED_PROPERTIES_WORKING_KEY in properties_files:
        properties_files.remove(EXTENDED_PROPERTIES_WORKING_KEY)

    return properties_files


get_property_city_udf = F.udf(get_property_city, StringType())
get_property_report_date_udf = F.udf(get_property_report_date, StringType())
get_amenity_status_udf = F.udf(get_amenity_status, schema)

query = f"select distinct name from {database}.airdna_monitoring.{market_table_name} where file_type='monthly_extended_properties'"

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
    logger.error(str(e))
    raise e
finally:
    connection.close()
    engine.dispose()

logger.info(city_list)

all_properties_files = get_all_properties_files()
if not all_properties_files:
    logger.info(f"No files under s3://{s3_bucket}/{EXTENDED_PROPERTIES_WORKING_KEY}")
    exit(0)

logger.info(all_properties_files)

# load data
monthly_properties_new = load_into_df()

# capture empty markets, if any
monthly_properties_new, empty_markets_list = filter_empty_markets(monthly_properties_new)

# Get all the markets in received files
all_received_markets = get_all_received_markets(monthly_properties_new)

# only get subscribed markets
monthly_properties_new, loaded_files = get_subscribed_properties(monthly_properties_new, city_list)

# # get the latest properties
monthly_properties_new_latest = create_latest_properties_df(
    monthly_properties_new, airdna_dwh_connection
)

monthly_properties_new_dedup = merge_with_existing(monthly_properties_new)

# examine the loaded markets
loaded_markets = [file[2] for file in loaded_files]
loaded_market_files = [{"file_path": file[0], "report_date": file[1]} for file in loaded_files]
logger.info(loaded_markets)
logger.info(loaded_market_files)

# immediately stop if there're unparsed markets. Markets could be unparsed for different reasons
# Instead of trying to figure out which one parsed or not, stop to investigate the cause first.
if empty_markets_list:
    msg = f"The following markets failed to load or appear to be missing: {empty_markets_list}. An empty file name indicates spark failed to parse the file name. Stop and investigate immediately"
    raise Exception(msg)

try:
    save_df_to_snowflake(monthly_properties_new_dedup, monthly_properties_new_latest, sf_options)

    #   monthly_properties_new = monthly_properties_new.repartition(2)
    #   monthly_properties_new.write.parquet(EXTENDED_PROPERTIES_CURATED_KEY, mode = 'append', partitionBy = ('report_date'))

    # gather stats
    log_data = gather_stats(monthly_properties_new)

    # save the stats
    logger.info("copy to snowflake")
    copy_to_snowflake(log_data, log_data_history_table_name, airdna_dwh_monitoring_connection)

    # move files to the archive directory; only archive the subscribed markets since the non subscribed markets are not
    # imported until it is inserted into dwh.airdna_monitoring.market table
    archive_file(loaded_market_files)

    unsubscribed_market = all_received_markets - city_list

    if unsubscribed_market:
        statements = [
            f"insert into {database}.airdna_monitoring.markets (file_type, name) values('monthly_extended_properties', '{market}');"
            for market in unsubscribed_market
        ]
        raise Exception(
            f"""The following markets are not subscribed and hence not loaded: {unsubscribed_market}. Subscribed markets have been uploaded. Please run the following statements
    to add them to the db table: {statements}"""
        )

except Exception as e:
    logger.error(str(e))
    raise
