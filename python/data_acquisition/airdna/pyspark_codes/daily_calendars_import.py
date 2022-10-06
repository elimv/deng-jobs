import argparse
import datetime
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


s3 = S3Hook()
secrets_manager = SecretsManager()
secret = json.loads(secrets_manager.get_secret("prod/ally/env"))
database_user = secret.get("SNOWFLAKE_USER")
database_password = secret.get("SNOWFLAKE_PASSWORD")


logger.info(f"Using database: {database} and s3 bucket: {s3_bucket}")

airdna_schema = "airdna"
airdna_monitoring = "airdna_monitoring"
calendar_table_name = "daily_calendars_new"
calendar_latest_table_name = "daily_calendars_new_latest"
market_table_name = "markets"
log_data_history_table_name = "data_job_history"

# just calendar

CALENDAR_WORKING_KEY = "airdna/working/daily_calendars_new/"
CALENDAR_CURATED_KEY = f"s3://{s3_bucket}/airdna/curated/daily_calendars_new/"
CALENDAR_RAW_ARCHIVE_KEY = f"airdna/archive/raw/daily_calendars_new/"

calendar_data_col_mapper = {
    "Property ID": "property_id",
    "Date": "target_date",
    "Status": "status",
    "Booked Date": "booked_date",
    "Price (USD)": "price_usd",
    "Price (Native)": "price_native",
    "Currency Native": "currency_native",
    "Reservation ID": "reservation_id",
    "Airbnb Property ID": "airbnb_property_id",
    "HomeAway Property ID": "homeaway_property_id",
}

daily_calendars_new_cols = [
    "property_id",
    "target_date",
    "status",
    "booked_date",
    "price_usd",
    "price_native",
    "currency_native",
    "reservation_id",
    "airbnb_property_id",
    "homeaway_property_id",
    "report_date",
]

daily_calendars_new_latest_cols = [
    "property_id",
    "target_date",
    "status",
    "booked_date",
    "price_usd",
    "price_native",
    "currency_native",
    "reservation_id",
    "airbnb_property_id",
    "homeaway_property_id",
    "report_date",
    "snapshot_date",
]


spark = SparkSession.builder.getOrCreate()

today = datetime.datetime.now().strftime("%Y-%m-%d")


def copy_to_snowflake(dataset, table_name, options):
    dataset.write.format("snowflake").options(**options).option("dbtable", table_name).mode(
        "append"
    ).save()


def get_all_calendar_files():

    all_calendar_files = s3.list_keys(s3_bucket, CALENDAR_WORKING_KEY)
    if all_calendar_files and CALENDAR_WORKING_KEY in all_calendar_files:
        all_calendar_files.remove(CALENDAR_WORKING_KEY)

    return all_calendar_files


def get_calendar_city(file_name):
    city = ""
    res = re.search("(.*)_(.*)_forward_(.*).csv", file_name)
    # we will parse the file as long as there's a city name in the file name
    if res is not None:
        city = res.group(2)

    return city


def get_calendar_report_date(file_name):
    report_date = None
    res = re.search("(.*)_(.*)_forward_(.*).csv", file_name)
    if res is not None:
        report_date = datetime.datetime.strptime(res.group(3), "%Y-%m-%d").date()

    return report_date


def filter_empty_markets(df):
    empty_markets = df.where(df.market.isNull())
    empty_markets_list = empty_markets.select("file_path").distinct().collect()
    df = df.where(df.market.isNotNull())

    return (df, empty_markets_list)


def get_subscribed_calendar(df, markets):
    df = df.where(df.market.isin(markets))
    paths = df.select("file_path", "report_date", "market").distinct().collect()
    return df, paths


def load_into_df():
    load_csv = spark.read.csv(
        f"s3://{s3_bucket}/{CALENDAR_WORKING_KEY}",
        header=True,
        quote='"',
        escape='"',
        multiLine=True,
    )

    load_csv = load_csv.select(
        [F.col(c).alias(calendar_data_col_mapper.get(c, c)) for c in load_csv.columns]
    )
    load_csv = load_csv.withColumn("file_path", input_file_name())
    load_csv = load_csv.withColumn("report_date", get_calendar_report_date_udf(load_csv.file_path))
    load_csv = load_csv.withColumn("target_date", F.to_date(F.col("target_date")))
    load_csv = load_csv.withColumn("booked_date", F.to_date(F.col("booked_date")))
    load_csv = load_csv.withColumn("snapshot_date", load_csv.report_date)
    load_csv = load_csv.filter(F.col("status").isin("R", "A", "B")).filter(~F.isnull("property_id"))
    load_csv = load_csv.withColumn("market", get_calendar_city_udf(load_csv.file_path))

    # filter out simple duplicates and invalid price_usd
    load_csv = load_csv.dropDuplicates(
        subset=["report_date", "property_id", "target_date", "market"]
    )
    load_csv = (
        load_csv.withColumn("price_usd_float", F.col("price_usd").cast("float"))
        .filter(~F.isnull("price_usd_float"))
        .drop("price_usd_float")
    )

    return load_csv


def save_df_to_snowflake(daily_calendars_new, daily_calendars_new_latest, sf_options):
    daily_calendars_new = daily_calendars_new.select(daily_calendars_new_cols)
    daily_calendars_new_latest = daily_calendars_new_latest.select(daily_calendars_new_latest_cols)

    copy_to_snowflake(daily_calendars_new, calendar_table_name, sf_options)

    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"create or replace table {database}.{airdna_schema}.{calendar_latest_table_name}_staging like {database}.{airdna_schema}.{calendar_latest_table_name} copy grants",
    )

    copy_to_snowflake(
        daily_calendars_new_latest, f"{calendar_latest_table_name}_staging", sf_options
    )

    # Swap tables
    spark._jvm.net.snowflake.spark.snowflake.Utils.runQuery(
        sf_options,
        f"alter table if exists {database}.{airdna_schema}.{calendar_latest_table_name}_staging swap with {database}.{airdna_schema}.{calendar_latest_table_name};",
    )


def create_latest_calendar_df(df, airdna_dwh_connection):
    query = f"select * from {database}.{airdna_schema}.{calendar_latest_table_name}"
    calendar_snapshot = (
        spark.read.format("snowflake")
        .options(**airdna_dwh_connection)
        .option("query", query)
        .load()
    )

    max_calendar = df.select(*[F.col(c.name).cast(c.dataType) for c in calendar_snapshot.schema])
    return_dataframe = max_calendar.union(calendar_snapshot)

    window = Window.partitionBy("property_id", "target_date").orderBy(F.col("report_date").desc())

    return_dataframe = return_dataframe.withColumn("rank", F.row_number().over(window))
    return_dataframe = return_dataframe.where(return_dataframe.rank == 1)

    return return_dataframe


def gather_stats(df):
    log = df.groupBy("file_path", "market", "report_date").count()
    df = df.withColumn(
        "target_after_booked", F.datediff(df.target_date, df.booked_date)
    ).withColumn("report_after_booked", F.datediff(df.report_date, df.booked_date))
    target_after_booked = df.groupBy("file_path", "target_after_booked").count()
    report_after_booked = df.groupBy("file_path", "report_after_booked").count()

    target_after_booked_count = (
        target_after_booked.groupby("file_path")
        .agg(F.collect_list(F.struct("target_after_booked", "count")))
        .withColumnRenamed(
            "collect_list(struct(target_after_booked, count))", "target_after_booked"
        )
    )

    report_after_booked_count = (
        report_after_booked.groupby("file_path")
        .agg(F.collect_list(F.struct("report_after_booked", "count")))
        .withColumnRenamed(
            "collect_list(struct(report_after_booked, count))", "report_after_booked"
        )
    )

    log_final = (
        target_after_booked_count.join(report_after_booked_count, "file_path")
        .withColumn("data", F.to_json(F.struct("target_after_booked", "report_after_booked")))
        .drop("target_after_booked", "report_after_booked")
    )
    log_final = log.join(log_final, "file_path")
    log_final = log_final.withColumn("last_run", F.current_timestamp())
    log_final = log_final.withColumn("last_run_ts", log_final.last_run.cast("long"))
    log_final = (
        log_final.drop("file_type")
        .withColumn("snapshot_date", log_final.report_date)
        .withColumnRenamed("count", "record_count")
    )

    output = [
        "file_type",
        "snapshot_date",
        "report_date",
        "record_count",
        "market",
        "data",
        "last_run",
        "last_run_ts",
    ]
    log_final = log_final.withColumn("file_type", F.lit("calendar_snapshots")).select(output)

    return log_final


def get_all_received_markets(df):
    markets = df.select("market").distinct().collect()
    ret = set()
    for m in markets:
        ret.add(m["market"])

    return ret


def save_data_to_S3(df):
    # read from the curated data location
    existing_df = spark.read.parquet(CALENDAR_CURATED_KEY)

    # This statement is super important -- it guarantees the dataframe has the same schema as the
    # data already in S3.
    df = df.select([F.col(c.name) for c in existing_df.schema])

    rs = df.select("report_date").distinct().collect()

    report_dates = []
    for r in rs:
        report_dates.append(str(r[0]))

    existing_df = existing_df.where(existing_df.report_date.isin(report_dates))
    existing_df = existing_df.withColumn("marker", F.lit(0))
    df = df.withColumn("marker", F.lit(1))

    df = existing_df.union(df)

    window = Window.partitionBy("property_id", "target_date", "report_date").orderBy(
        F.col("marker").desc()
    )
    df = df.withColumn("rank", F.row_number().over(window))
    df = df.where(df.rank == 1)
    df = df.drop("marker", "rank")
    df = df.repartition(5)
    df.write.parquet(CALENDAR_CURATED_KEY, mode="overwrite", partitionBy=("report_date"))


def archive_file(paths):
    for path in paths:
        archive_key = (
            CALENDAR_RAW_ARCHIVE_KEY
            + "/"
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


get_calendar_city_udf = F.udf(get_calendar_city, StringType())
get_calendar_report_date_udf = F.udf(get_calendar_report_date, DateType())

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

airdna_dwh_monitoring_connection = dict(
    sfUrl="yq44389.us-east-1.snowflakecomputing.com",
    sfUser=database_user,
    sfPassword=database_password,
    sfDatabase=database,
    sfSchema=airdna_monitoring,
    sfWarehouse=warehouse,
    sfRole=role,
)

query = f"select distinct name from {database}.airdna_monitoring.{market_table_name} where file_type='calendar_snapshots'"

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
    raise
finally:
    connection.close()
    engine.dispose()

# print(f'List of cities subscribed to for calendar data: {city_list}')

all_calendar_files = get_all_calendar_files()
if not all_calendar_files:
    logger.info(f"No files under s3://{s3_bucket}/{CALENDAR_WORKING_KEY}")
    exit(0)

# # load data
daily_calendars_new = load_into_df()

# capture empty markets, if any
daily_calendars_new, empty_markets_list = filter_empty_markets(daily_calendars_new)

# Get all the markets in received files
all_received_markets = get_all_received_markets(daily_calendars_new)

# only get subscribed markets
daily_calendars_new, loaded_files = get_subscribed_calendar(daily_calendars_new, city_list)

# get latest calendar
daily_calendars_new_latest = create_latest_calendar_df(daily_calendars_new, sf_options)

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

    # save to snowflake
    save_df_to_snowflake(daily_calendars_new, daily_calendars_new_latest, sf_options)

    if not testing:
        # save to s3
        save_data_to_S3(daily_calendars_new)

    # gather stats
    log_data = gather_stats(daily_calendars_new)

    # save the stats
    logger.info("copy to snowflake")
    copy_to_snowflake(log_data, log_data_history_table_name, airdna_dwh_monitoring_connection)

    # move files to the archive directory; only archive the subscribed markets since the non subscribed markets are not
    # imported until it is inserted into dwh.airdna_monitoring.market table
    archive_file(loaded_market_files)

    unsubscribed_market = all_received_markets - city_list

    if unsubscribed_market:
        statements = [
            logger.info(
                "insert into {database}.airdna_monitoring.markets (file_type, name) values('calendar_snapshots', '{market}');"
            )
            for market in unsubscribed_market
        ]
        raise ValueError(
            f"""The following markets are not subscribed and hence not loaded: {unsubscribed_market}. Subscribed markets have been uploaded. Please run the following statements
    to add them to the db table: {statements}"""
        )

except Exception as e:
    raise
