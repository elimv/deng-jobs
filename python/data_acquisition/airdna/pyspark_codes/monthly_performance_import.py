import argparse
import json
import logging
import os
import pyspark.sql.functions as F
import re
from dengbase.aws.s3_hook import S3Hook
from dengbase.aws.secrets_manager import SecretsManager
from pyspark.sql import Row, SparkSession, Window
from pyspark.sql.functions import input_file_name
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
monthly_performance_table_name = "monthly_performance_new"
monthly_performance_latest_table_name = "monthly_performance_new_latest"
market_table_name = "markets"
log_data_history_table_name = "data_job_history"


spark = SparkSession.builder.getOrCreate()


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

MONTHLY_PERFORMANCE_WORKING_KEY = "airdna/working/monthly_performance/"
MONTHLY_PERFORMANCE_RAW_ARCHIVE_KEY = "airdna/archive/raw/monthly_performance/"

monthly_performance_col_mapper = {
    "Property ID": "property_id",
    "Property Type": "property_type",
    "Listing Type": "listing_type",
    "Bedrooms": "bedrooms",
    "Reporting Month": "reporting_month",
    "Occupancy Rate": "occupancy_rate",
    "Revenue (USD)": "revenue_usd",
    "Revenue (Native)": "revenue_native",
    "ADR (USD)": "adr_usd",
    "ADR (Native)": "adr_native",
    "Number of Reservations": "number_of_reservations",
    "Reservation Days": "reservation_days",
    "Available Days": "available_days",
    "Blocked Days": "blocked_days",
    "Country": "country",
    "State": "state",
    "City": "city",
    "Zipcode": "zip_code",
    "Zip code": "zip_code",
    "Neighborhood": "neighborhood",
    "Metropolitan Statistical Area": "metropolitan_statistical_area",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Active": "active",
    "Scraped During Month": "scraped_during_month",
    "Currency Native": "currency_native",
    "Airbnb Property ID": "airbnb_property_id",
    "Airbnb Host ID": "airbnb_host_id",
    "HomeAway Property ID": "home_away_property_id",
    "HomeAway Property Manager": "home_away_property_manager",
}

monthly_performance_new_cols = [
    "property_id",
    "property_type",
    "listing_type",
    "bedrooms",
    "reporting_month",
    "occupancy_rate",
    "revenue_usd",
    "revenue_native",
    "adr_usd",
    "adr_native",
    "number_of_reservations",
    "reservation_days",
    "available_days",
    "blocked_days",
    "country",
    "state",
    "city",
    "zip_code",
    "neighborhood",
    "metropolitan_statistical_area",
    "latitude",
    "longitude",
    "active",
    "scraped_during_month",
    "currency_native",
    "airbnb_property_id",
    "airbnb_host_id",
    "home_away_property_id",
    "home_away_property_manager",
    "report_date",
]

monthly_performance_new_latest_cols = [
    "property_id",
    "property_type",
    "listing_type",
    "bedrooms",
    "reporting_month",
    "occupancy_rate",
    "revenue_usd",
    "revenue_native",
    "adr_usd",
    "adr_native",
    "number_of_reservations",
    "reservation_days",
    "available_days",
    "blocked_days",
    "country",
    "state",
    "city",
    "zip_code",
    "neighborhood",
    "metropolitan_statistical_area",
    "latitude",
    "longitude",
    "active",
    "scraped_during_month",
    "currency_native",
    "airbnb_property_id",
    "airbnb_host_id",
    "home_away_property_id",
    "home_away_property_manager",
    "report_date",
    "snapshot_date",
]


# Helper functions
def copy_to_snowflake(dataset, table_name, options):
    return (
        dataset.write.format("snowflake")
        .options(**options)
        .option("dbtable", table_name)
        .mode("append")
        .save()
    )


def get_all_performance_files():

    performance_files = s3hook.list_keys(s3_bucket, MONTHLY_PERFORMANCE_WORKING_KEY)
    if performance_files and MONTHLY_PERFORMANCE_WORKING_KEY in performance_files:
        performance_files.remove(MONTHLY_PERFORMANCE_WORKING_KEY)

    return performance_files


def get_subscribed_performance(df, city_list):
    df = df.where(df.market.isin(city_list))
    paths = df.select("file_path", "report_date", "market").distinct().collect()
    return df, paths


def get_property_city(file_path):
    file_name = file_path.split("/")[-1]
    res = re.search("([^-]*)-(.*)_1Month_Monthly_Match_(.*).csv", file_name)
    if res is not None:
        city = res.group(2).replace("-", "")
        return city
    return None


def get_property_report_date(file_name):
    regex_list = [
        ".*_1Month_Monthly_Match_(.*).csv",
        ".*_Monthly_Match_(.*).csv",
        ".*_Airbnb_1Month_Monthly_(.*).csv",
    ]
    for regex in regex_list:
        res = re.search(regex, file_name)
        if res is not None:
            return str(res.group(1))
    return None


def load_into_df():
    load_csv = spark.read.csv(
        f"s3://{s3_bucket}/{MONTHLY_PERFORMANCE_WORKING_KEY}",
        header=True,
        quote='"',
        escape='"',
        multiLine=True,
    )
    load_csv = load_csv.select(
        [F.col(c).alias(monthly_performance_col_mapper.get(c, c)) for c in load_csv.columns]
    )
    load_csv = load_csv.withColumn("file_path", input_file_name())
    load_csv = load_csv.withColumn("market", get_property_city_udf(load_csv.file_path))
    load_csv = load_csv.withColumn("report_date", get_property_report_date_udf(load_csv.file_path))
    load_csv = load_csv.withColumn("snapshot_date", load_csv.report_date)

    return load_csv


def merge_with_existing(df):
    query = f"select * from {database}.{airdna_schema}.{monthly_performance_table_name}"

    existing_df = spark.read.format("snowflake").options(**sf_options).option("query", query).load()

    existing_df = existing_df.toDF(*[c.lower() for c in existing_df.columns])

    df = df.select(*[F.col(c.name).cast(c.dataType) for c in existing_df.schema])

    existing_df = existing_df.withColumn("ds_marker", F.lit(0))
    df = df.withColumn("ds_marker", F.lit(1))

    return_df = existing_df.union(df)

    window = Window.partitionBy("property_id", "reporting_month").orderBy(F.col("ds_marker").desc())
    return_df = return_df.withColumn("rank", F.row_number().over(window))
    return_df = return_df.where(return_df.rank == 1).select(monthly_performance_new_cols)

    return return_df


def create_latest_performance(df, sf_options):
    query = f"select * from {database}.{airdna_schema}.{monthly_performance_latest_table_name}"
    monthly_performance_snapshot = (
        spark.read.format("snowflake").options(**sf_options).option("query", query).load()
    )

    monthly_performance_snapshot = monthly_performance_snapshot.toDF(
        *[c.lower() for c in monthly_performance_snapshot.columns]
    )

    max_monthly_performance = df.select(
        *[F.col(c.name).cast(c.dataType) for c in monthly_performance_snapshot.schema]
    )
    max_monthly_performance = max_monthly_performance.select(monthly_performance_new_latest_cols)

    monthly_performance_new_latest = max_monthly_performance.union(monthly_performance_snapshot)

    # to deal with ties within window partitions, a tiebreaker column is added
    # We want the most performance data for the most recent reporting month
    window = Window.partitionBy("property_id").orderBy(F.col("reporting_month").desc())
    monthly_performance_new_latest = monthly_performance_new_latest.withColumn(
        "rank", F.row_number().over(window)
    )

    monthly_performance_new_latest = monthly_performance_new_latest.where(
        monthly_performance_new_latest.rank == 1
    ).select(monthly_performance_new_latest_cols)

    return monthly_performance_new_latest


def filter_empty_markets(df):
    empty_markets = df.where(df.market.isNull())
    empty_markets_list = empty_markets.select("file_path").distinct().collect()
    df = df.where(df.market.isNotNull())
    paths = df.select("file_path", "report_date", "market").distinct().collect()

    return (df, empty_markets_list)


def get_all_received_markets(df):
    markets = df.select("market").distinct().collect()
    ret = set()
    for m in markets:
        ret.add(m["market"])

    return ret


def save_df_to_snowflake(monthly_performance, monthly_performance_latest, sf_options):
    monthly_performance = monthly_performance.select(monthly_performance_new_cols)
    monthly_performance_latest = monthly_performance_latest.select(
        monthly_performance_new_latest_cols
    )

    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"create or replace table {database}.{airdna_schema}.{monthly_performance_table_name}_staging like {database}.{airdna_schema}.{monthly_performance_table_name} copy grants",
    )

    copy_to_snowflake(monthly_performance, f"{monthly_performance_table_name}_staging", sf_options)

    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"alter table if exists {database}.{airdna_schema}.{monthly_performance_table_name}_staging swap with {database}.{airdna_schema}.{monthly_performance_table_name};",
    )

    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"create or replace table {database}.{airdna_schema}.{monthly_performance_latest_table_name}_staging like {database}.{airdna_schema}.{monthly_performance_latest_table_name} copy grants",
    )

    copy_to_snowflake(
        monthly_performance_latest, f"{monthly_performance_latest_table_name}_staging", sf_options
    )

    # Swap tables
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"alter table if exists {database}.{airdna_schema}.{monthly_performance_latest_table_name}_staging swap with {database}.{airdna_schema}.{monthly_performance_latest_table_name};",
    )


def gather_stats(df):
    log_final = df.groupBy("file_path", "city", "report_date").count()
    log_final = log_final.withColumn("last_run", F.current_timestamp())
    log_final = log_final.withColumn("last_run_ts", log_final.last_run.cast("long"))

    log_final = (
        log_final.withColumn("data", F.lit(""))
        .withColumn("snapshot_date", log_final.report_date)
        .withColumnRenamed("count", "record_count")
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
    log_final = log_final.withColumn("file_type", F.lit("monthly_performance")).select(output)

    return log_final


def archive_file(paths):
    for path in paths:
        archive_key = (
            MONTHLY_PERFORMANCE_RAW_ARCHIVE_KEY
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


get_property_city_udf = F.udf(get_property_city, StringType())
get_property_report_date_udf = F.udf(get_property_report_date, StringType())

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

query = f"select distinct name from {database}.airdna_monitoring.{market_table_name} where file_type='monthly_performance'"

city_list = set()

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

logger.info(f"List of cities subscribed to for calendar data: {city_list}")

all_performance_files = get_all_performance_files()
if not all_performance_files:
    logger.info(f"No files under s3://{s3_bucket}/{MONTHLY_PERFORMANCE_WORKING_KEY}")
    exit(0)

monthly_performance = load_into_df()

# capture empty markets, if any
monthly_performance, empty_markets_list = filter_empty_markets(monthly_performance)

# Get all the markets in received files
all_received_markets = get_all_received_markets(monthly_performance)

# only get subscribed markets
monthly_performance, loaded_files = get_subscribed_performance(monthly_performance, city_list)

# get latest calendar
monthly_performance_latest = create_latest_performance(monthly_performance, sf_options)

# dedupe monthly performance data with the ones in the db
monthly_performance_deduped = merge_with_existing(monthly_performance)

# examine the loaded markets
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

    # save to snowflake
    save_df_to_snowflake(monthly_performance_deduped, monthly_performance_latest, sf_options)

    # gather stats
    log_data = gather_stats(monthly_performance)

    # save the stats
    logger.info("copy to snowflake")
    copy_to_snowflake(log_data, log_data_history_table_name, airdna_dwh_monitoring_connection)

    # move files to the archive directory; only archive the subscribed markets since the non subscribed markets are not
    # imported until it is inserted into dwh.airdna_monitoring.market table
    archive_file(loaded_market_files)

    unsubscribed_market = all_received_markets - city_list

    if unsubscribed_market:
        statements = [
            f"insert into {database}.airdna_monitoring.markets (file_type, name) values('monthly_performance', '{market}');"
            for market in unsubscribed_market
        ]
        raise Exception(
            f"""The following markets are not subscribed and hence not loaded: {unsubscribed_market}. Subscribed markets have been uploaded. Please run the following statements
    to add them to the db table: {statements}"""
        )


except Exception as e:
    logger.error(str(e))
    raise
